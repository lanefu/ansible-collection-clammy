import copy
import importlib.util
import pathlib
import shutil
import subprocess
import unittest

import jinja2
import yaml
from ansible.module_utils.parsing.convert_bool import boolean

ROLE = pathlib.Path(__file__).resolve().parents[1]
PLUGIN = ROLE.parents[1] / 'plugins/filter/dnsmasq_boot.py'
spec = importlib.util.spec_from_file_location('dnsmasq_boot', PLUGIN)
boot_plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boot_plugin)
DEFAULTS = yaml.safe_load((ROLE / 'defaults/main.yml').read_text())
MAC = '02:00:00:00:00:01'
BOOT = 'pxelinux.0,router,192.0.2.1'
PROFILE = {
    'interface': 'provisioning',
    'tftp_server': '192.0.2.10',
    'boot_file': 'snp-arm64.efi',
    'script_url': 'http://192.0.2.10:7080/ipxe/script/auto.ipxe',
}
RESERVATION = {'mac_address': [MAC], 'name': 'board', 'address': '192.0.2.20', 'lease_time': '4h'}


def render(reservation, profile=None, *, profiles=None, fallback=BOOT, dhcp=True):
    env = jinja2.Environment(trim_blocks=True, keep_trailing_newline=True, undefined=jinja2.StrictUndefined)
    env.filters['bool'] = lambda value: boolean(value, strict=False)
    env.filters['lanefu.clammy.dnsmasq_boot_config'] = boot_plugin.dnsmasq_boot_config
    data = copy.deepcopy(DEFAULTS)
    data.update(dnsmasq_enable_dhcp=dhcp, dnsmasq_dhcp_boot=fallback,
                dnsmasq_dhcp_boot_profiles=profiles or {}, dnsmasq_tinkerbell_boot=profile or {},
                dnsmasq_dhcp_host_reservations=reservation if isinstance(reservation, list) else [reservation],
                dnsmasq_dhcp_scopes=[{'interface': 'provisioning', 'start': '192.0.2.100',
                                     'end': '192.0.2.200', 'netmask': '255.255.255.0'}])
    return env.from_string((ROLE / 'templates/etc/dnsmasq.conf.j2').read_text()).render(data)


def matches(condition, tags):
    if condition.startswith('!'):
        return condition[1:] not in tags
    return condition in tags


def boot_for(config, mac, interface, arch, userclass, vendorclass=""):
    """Evaluate the rendered rules' tag predicates as an offline regression check."""
    tags = {interface}
    lines = config.splitlines()
    for line in lines:
        if line.startswith('dhcp-host='):
            fields = line.split('=', 1)[1].split(',')
            if mac in fields:
                tags.update(field[4:] for field in fields if field.startswith('set:'))
        elif line.startswith('dhcp-match='):
            tag, option, value = line.split('=', 1)[1].split(',')
            if option == 'option:client-arch' and str(arch) == value:
                tags.add(tag[4:])
        elif line.startswith('dhcp-vendorclass='):
            tag, value = line.split('=', 1)[1].split(',')
            if value in vendorclass:
                tags.add(tag[4:])
        elif line.startswith('dhcp-userclass='):
            tag, value = line.split('=', 1)[1].split(',')
            if value in userclass:
                tags.add(tag[4:])
    for line in lines:
        if line.startswith('tag-if='):
            tag, *conditions = line.split('=', 1)[1].split(',')
            if all(matches(p[4:], tags) for p in conditions):
                tags.add(tag[4:])
    applicable = []
    for line in lines:
        if line.startswith('dhcp-boot='):
            fields = line.split('=', 1)[1].split(',')
            conditions = [p[4:] for p in fields if p.startswith('tag:')]
            if all(matches(p, tags) for p in conditions):
                applicable.append(','.join(p for p in fields if not p.startswith('tag:')))
    return applicable


class TinkerbellConfig(unittest.TestCase):
    def test_disabled_profile_preserves_legacy(self):
        config = render(RESERVATION, {})
        self.assertEqual(config, render(RESERVATION, PROFILE))
        self.assertIn(f'dhcp-boot={BOOT}\n', config)
        self.assertIn(f'dhcp-host={MAC},board,192.0.2.20,4h\n', config)
        self.assertNotIn('clammy-dhcp-', config)

    def test_enrollment_and_negative_cases(self):
        config = render(dict(RESERVATION, boot_profile='tinkerbell'), PROFILE)
        self.assertIn(f'dhcp-host={MAC},set:clammy-dhcp-profile-tinkerbell,set:clammy-dhcp-boot-0-scope-0,board,192.0.2.20,4h\n', config)
        self.assertNotIn('id:*', config)
        cases = [
            (MAC, 'provisioning', 11, '', 'snp-arm64.efi,,192.0.2.10'),
            (MAC, 'provisioning', 11, 'iPXE', PROFILE['script_url']),
            (MAC, 'provisioning', 11, 'Tinkerbell', PROFILE['script_url']),
            ('02:00:00:00:00:02', 'provisioning', 11, '', BOOT),
            ('02:00:00:00:00:02', 'provisioning', 11, 'iPXE', BOOT),
            (MAC, 'other', 11, '', BOOT),
            (MAC, 'other', 11, 'Tinkerbell', BOOT),
            (MAC, 'provisioning', 7, '', BOOT),
            (MAC, 'provisioning', 7, 'iPXE', BOOT),
            (MAC, 'provisioning', None, '', BOOT),
            (MAC, 'provisioning', None, 'iPXE', BOOT),
            (MAC, 'provisioning', 11, 'unrecognized', 'snp-arm64.efi,,192.0.2.10'),
        ]
        for mac, interface, arch, userclass, expected in cases:
            with self.subTest(mac=mac, interface=interface, arch=arch, userclass=userclass):
                self.assertEqual(boot_for(config, mac, interface, arch, userclass), [expected])
        self.assertEqual(boot_for(render(RESERVATION, PROFILE), MAC, 'provisioning', 11, 'iPXE'), [BOOT])

    def test_native_uboot_pxe_opt_in(self):
        config = render(dict(RESERVATION, boot_profile='tinkerbell', native_pxe=True), PROFILE)
        native = 'pxelinux.0,,192.0.2.10'
        self.assertEqual(boot_for(config, MAC, 'provisioning', None, '', 'U-Boot.armv8'), [native])
        self.assertEqual(boot_for(config, MAC, 'provisioning', 11, '', 'U-Boot.armv8'), ['snp-arm64.efi,,192.0.2.10'])
        self.assertEqual(boot_for(config, MAC, 'provisioning', 11, 'iPXE', 'U-Boot.armv8'), [PROFILE['script_url']])
        self.assertEqual(boot_for(config, MAC, 'other', None, '', 'U-Boot.armv8'), [BOOT])
        self.assertEqual(boot_for(config, MAC, 'provisioning', None, '', 'other'), [BOOT])
        self.assertEqual(boot_for(config, '02:00:00:00:00:02', 'provisioning', None, '', 'U-Boot.armv8'), [BOOT])
        legacy = render(dict(RESERVATION, boot_profile='tinkerbell'), PROFILE)
        self.assertEqual(boot_for(legacy, MAC, 'provisioning', None, '', 'U-Boot.armv8'), [BOOT])

    def test_mac_only_lease_opt_in(self):
        config = render(dict(RESERVATION, boot_profile='tinkerbell', ignore_client_id=True), PROFILE)
        self.assertIn(f'dhcp-host={MAC},set:clammy-dhcp-profile-tinkerbell,set:clammy-dhcp-boot-0-scope-0,id:*,board,192.0.2.20,4h\n', config)

    @unittest.skipUnless(shutil.which('dnsmasq'), 'dnsmasq binary not installed')
    def test_dnsmasq_syntax(self):
        config = render(dict(RESERVATION, boot_profile='tinkerbell', native_pxe=True), PROFILE)
        subprocess.run(['dnsmasq', '--test', '--conf-file=/dev/stdin'], input=config, text=True, check=True)


if __name__ == '__main__':
    unittest.main()
