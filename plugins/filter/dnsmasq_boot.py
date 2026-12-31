"""Normalize optional DHCP boot profiles into native dnsmasq directives."""

import re
from collections import defaultdict
from collections.abc import Mapping
from itertools import combinations

from ansible.errors import AnsibleFilterError
from ansible.module_utils.parsing.convert_bool import boolean


def _mapping(value, context, keys=None):
    if not isinstance(value, Mapping):
        raise AnsibleFilterError(f"{context} must be a mapping")
    if keys is not None and set(value) - set(keys):
        raise AnsibleFilterError(f"{context} has unknown fields: {', '.join(sorted(map(str, set(value) - set(keys))))}")
    return value


def _list(value, context):
    if not isinstance(value, (list, tuple)):
        raise AnsibleFilterError(f"{context} must be a list")
    return value


def _token(value, context, pattern=r"[A-Za-z0-9_][A-Za-z0-9_-]*"):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise AnsibleFilterError(f"{context} must contain a valid name")
    return value


def _field(value, context):
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise AnsibleFilterError(f"{context} must be a nonempty string or number")
    result = str(value)
    if not result or not result.strip() or any(char in result for char in ",\r\n\x00"):
        raise AnsibleFilterError(f"{context} must be a nonempty dnsmasq field without commas or newlines")
    return result


def _legacy_profile(legacy):
    """Translate the existing Tinkerbell inventory into an ordinary profile."""
    context = "dnsmasq_tinkerbell_boot"
    values = _mapping(legacy, context)
    return {
        'interface': values.get('interface'),
        'flags': ['native_pxe'],
        'matches': [{'tag': 'arm64efi', 'option': 'client-arch', 'value': 11}],
        'user_classes': [
            {'tag': 'ipxe', 'value': 'Tinkerbell'},
            {'tag': 'ipxe', 'value': 'iPXE'},
        ],
        'vendor_classes': [{'tag': 'uboot', 'value': 'U-Boot.armv8'}],
        'rules': [
            {'tags': ['native_pxe', 'uboot', '!arm64efi', '!ipxe'],
             'filename': 'pxelinux.0', 'server': _field(values.get('tftp_server'), f"{context}.tftp_server")},
            {'tags': ['arm64efi', '!ipxe'],
             'filename': values.get('boot_file'), 'server': values.get('tftp_server')},
            {'tags': ['arm64efi', 'ipxe'], 'filename': values.get('script_url')},
        ],
    }


def _classifications(profile, prefix, context):
    directives = []
    tags = set()
    for field, directive in (
        ('matches', 'dhcp-match'),
        ('user_classes', 'dhcp-userclass'),
        ('vendor_classes', 'dhcp-vendorclass'),
    ):
        for entry in _list(profile.get(field, []), f"{context}.{field}"):
            keys = ('tag', 'option', 'value') if field == 'matches' else ('tag', 'value')
            _mapping(entry, f"{context}.{field} entry", keys)
            tag = _token(entry.get('tag'), f"{context}.{field}.tag")
            tags.add(tag)
            arguments = [f"set:{prefix}-match-{tag}"]
            if field == 'matches':
                option = _field(entry.get('option'), f"{context}.{field}.option")
                if not option.isdecimal():
                    _token(option, f"{context}.{field}.option")
                    option = f"option:{option}"
                arguments.append(option)
                if entry.get('value') is not None:
                    arguments.append(_field(entry['value'], f"{context}.{field}.value"))
            else:
                arguments.append(_field(entry.get('value'), f"{context}.{field}.value"))
            directives.append(f"{directive}={','.join(arguments)}")
    return directives, tags


def _rules(profile, prefix, classifiers, context):
    """Require boot rules to be mutually exclusive by their tag predicates."""
    directives = []
    stages = []
    conditions = []
    flags = {_token(flag, f"{context}.flags") for flag in _list(profile.get('flags', []), f"{context}.flags")}
    if flags & classifiers:
        raise AnsibleFilterError(f"{context}.flags cannot overlap classification tags")
    entries = _list(profile.get('rules'), f"{context}.rules")
    if not entries:
        raise AnsibleFilterError(f"{context}.rules must contain at least one boot rule")
    for index, entry in enumerate(entries):
        rule = f"{context}.rules[{index}]"
        _mapping(entry, rule, ('tags', 'filename', 'server', 'server_name'))
        required = set()
        excluded = set()
        rule_tags = []
        for predicate in _list(entry.get('tags', []), f"{rule}.tags"):
            if not isinstance(predicate, str):
                raise AnsibleFilterError(f"{rule}.tags must contain tag names")
            negated = predicate.startswith('!')
            tag = _token(predicate[1:] if negated else predicate, f"{rule}.tags")
            if tag not in classifiers and tag not in flags:
                raise AnsibleFilterError(f"{rule} references unknown tag {tag!r}")
            (excluded if negated else required).add(tag)
            kind = 'match' if tag in classifiers else 'flag'
            rule_tags.append(f"tag:{'!' if negated else ''}{prefix}-{kind}-{tag}")
        if required & excluded:
            raise AnsibleFilterError(f"{rule} requires and excludes the same tag")
        conditions.append((required, excluded))
        stage = f"{prefix}-stage-{index}"
        stages.append(stage)
        predicates = [f"set:{stage}", f"tag:{prefix}-eligible", *rule_tags]
        directives.append(f"tag-if={','.join(predicates)}")
        filename = _field(entry.get('filename'), f"{rule}.filename")
        boot = [f"tag:{stage}", filename]
        server = entry.get('server')
        server_name = entry.get('server_name')
        if server is not None or server_name is not None:
            boot.append(_field(server_name, f"{rule}.server_name") if server_name is not None else '')
        if server is not None:
            boot.append(_field(server, f"{rule}.server"))
        directives.append(f"dhcp-boot={','.join(boot)}")

    for (first, (required, excluded)), (second, (other_required, other_excluded)) in combinations(enumerate(conditions), 2):
        if not (required & other_excluded or excluded & other_required):
            raise AnsibleFilterError(
                f"{context}.rules[{first}] and rules[{second}] may overlap; "
                "separate their tag conditions"
            )
    return directives, stages, flags


def dnsmasq_boot_config(reservations, profiles, legacy, fallback):
    """Return boot directives and generated reservation tags, indexed by reservation."""
    selected = defaultdict(list)
    for index, reservation in enumerate(reservations):
        name = reservation.get('boot_profile')
        if name is not None and name != '':
            selected[_token(name, "reservation boot_profile")].append((index, reservation))

    directives = []
    host_tags = {}
    stages = []
    if selected:
        profiles = dict(_mapping(profiles, "dnsmasq_dhcp_boot_profiles"))
        if legacy and 'tinkerbell' in profiles:
            raise AnsibleFilterError(
                "dnsmasq_tinkerbell_boot conflicts with dnsmasq_dhcp_boot_profiles.tinkerbell"
            )
        if 'tinkerbell' in selected and legacy:
            profiles['tinkerbell'] = _legacy_profile(legacy)

        enrolled = set()
        for profile_index, (name, hosts) in enumerate(selected.items()):
            context = f"dnsmasq_dhcp_boot_profiles.{name}"
            if name not in profiles:
                raise AnsibleFilterError(f"reservation selects unknown boot profile {name!r}")
            profile = _mapping(profiles[name], context, (
                'interface', 'matches', 'user_classes', 'vendor_classes', 'flags', 'rules',
            ))
            # Internal names exceed Linux's interface-name limit, so an ingress
            # tag cannot impersonate an enrollment or a classification.
            prefix = f"clammy-dhcp-boot-{profile_index}"
            profile_tag = f"clammy-dhcp-profile-{name}"
            classifiers, classifier_tags = _classifications(profile, prefix, context)
            rules, profile_stages, flags = _rules(profile, prefix, classifier_tags, context)

            scopes = {}
            for index, reservation in hosts:
                interface = reservation.get('boot_interface', profile.get('interface'))
                _token(interface, f"reservation {index} boot_interface", r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,14}")
                macs = _list(reservation.get('mac_address'), f"reservation {index} mac_address")
                if not macs:
                    raise AnsibleFilterError(f"reservation {index} boot profile requires at least one MAC address")
                for mac in macs:
                    mac = _token(mac, f"reservation {index} mac_address", r"(?:[a-fA-F0-9]{2}:){5}[a-fA-F0-9]{2}")
                    identity = (mac.lower(), interface)
                    if identity in enrolled:
                        raise AnsibleFilterError(f"duplicate boot enrollment for {mac} on {interface}")
                    enrolled.add(identity)
                if interface not in scopes:
                    scopes[interface] = f"{prefix}-scope-{len(scopes)}"
                reservation_flags = list(_list(reservation.get('boot_tags', []), f"reservation {index} boot_tags"))
                if boolean(reservation.get('native_pxe', False), strict=False):
                    if 'native_pxe' not in flags:
                        raise AnsibleFilterError(f"reservation {index} native_pxe has no matching boot rule")
                    reservation_flags.append('native_pxe')
                tags = [profile_tag, scopes[interface]]
                for flag in dict.fromkeys(_token(flag, f"reservation {index} boot_tags") for flag in reservation_flags):
                    if flag not in flags:
                        raise AnsibleFilterError(f"reservation {index} boot tag {flag!r} is not declared by profile {name!r}")
                    tags.append(f"{prefix}-flag-{flag}")
                host_tags[index] = tags

            directives.extend(classifiers)
            for interface, scope in scopes.items():
                directives.append(f"tag-if=set:{prefix}-eligible,tag:{interface},tag:{scope},tag:{profile_tag}")
            directives.extend(rules)
            stages.extend(profile_stages)

    if fallback:
        # Preserve the historical fallback and only exclude profile stages.
        conditions = [f"tag:!{stage}" for stage in stages]
        directives.append(f"dhcp-boot={','.join([*conditions, fallback])}")

    return {'directives': directives, 'host_tags': host_tags, 'selected': bool(selected)}


class FilterModule:
    def filters(self):
        return {'dnsmasq_boot_config': dnsmasq_boot_config}
