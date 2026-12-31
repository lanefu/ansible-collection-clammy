# ansible-dnsmasq

Ansible role to install/configure DNSMasq

## Build Status

### GitHub Actions

![Molecule Test](https://github.com/mrlesmithjr/ansible-dnsmasq/workflows/Molecule%20Test/badge.svg)

## Requirements

For any required Ansible roles, review:
[requirements.yml](requirements.yml)

## Role Variables

[defaults/main.yml](defaults/main.yml)

### Optional DHCP boot profiles

`dnsmasq_dhcp_boot_profiles` defaults to `{}`. A profile only participates in
DHCP when at least one reservation explicitly selects its name. DNS-only
configuration and ordinary DHCP clients do not require boot profiles or a
provisioning server. The role does not start a TFTP service unless the existing
`dnsmasq_enable_tftp` option is enabled independently.

The following example defines a two-stage ARM64 UEFI/iPXE boot profile. The
profile name is arbitrary. Addresses and interface are documentation fixtures.

```yaml
dnsmasq_dhcp_boot_profiles:
  laboratory:
    interface: provisioning
    flags: [native_pxe]
    matches:
      - {tag: arm64, option: client-arch, value: 11}
    user_classes:
      - {tag: ipxe, value: iPXE}
    vendor_classes:
      - {tag: uboot, value: U-Boot.armv8}
    rules:
      - tags: [arm64, '!ipxe']
        filename: snp-arm64.efi
        server: 192.0.2.10
      - tags: [arm64, ipxe]
        filename: http://192.0.2.10:7080/boot.ipxe
      - tags: [native_pxe, uboot, '!arm64', '!ipxe']
        filename: pxelinux.0
        server: 192.0.2.10
dnsmasq_dhcp_host_reservations:
  - name: board
    mac_address: ['02:00:00:00:00:01']
    address: 192.0.2.20
    lease_time: 4h
    boot_profile: laboratory
    boot_tags: [native_pxe]
    ignore_client_id: true
```

Each selected profile requires a default `interface` or a `boot_interface`
override on every enrolled reservation. Optional match declarations map native
DHCP option, user-class or vendor-class predicates to local profile tags.
Multiple declarations can set the same tag, as with alternative iPXE class
strings. Match `option` accepts native option names or numeric option numbers;
`value` may be omitted to match presence. User and vendor classes require a
value. Their matching semantics follow dnsmasq's native substring rules.

`flags` declares tags that reservations can activate with `boot_tags`. Flags
must not share names with DHCP classifications. Each rule requires a `filename`
(filename or URL), optionally `server` (next-server address) and `server_name`.
Its `tags` are native conjunctions with `!` negation. Separate any two rules
with an opposing tag condition so they cannot produce competing boot responses.
Unknown profile names, conflicting or malformed tags, missing interface, and
ambiguous rules fail preflight validation. Every stage is scoped both to the
selected reservation MAC and its ingress interface. Rule validation is followed
by native dnsmasq candidate syntax validation before configuration replacement.

Other requests receive the existing `dnsmasq_dhcp_boot` value. Set it to `''`
to omit that default response. A normal reservation does not require a
`boot_profile`, `boot_interface` or `boot_tags`; remove `boot_profile` to withdraw
eligibility and retain the reservation. `ignore_client_id: true` independently
selects MAC-only lease identity for a client that changes DHCP identifiers.

### Compatibility with Tinkerbell enrollment

The existing `dnsmasq_tinkerbell_boot` mapping (`interface`, `tftp_server`,
`boot_file`, `script_url`) remains supported and is translated into a generic
profile named `tinkerbell`. It recognizes both `iPXE` and `Tinkerbell` user classes,
ARM64 UEFI architecture 11 and the optional `native_pxe: true` U-Boot probe.
`boot_interface` remains a per-reservation override, including for legacy
profiles. No migration is required for existing inventories. To explicitly
migrate, define the new `tinkerbell` profile with the same native rules, remove
the legacy mapping and replace `native_pxe: true` with `boot_tags: [native_pxe]`.
Do not specify both definitions. A generic Tinkerbell profile uses the service's
actual boot filename, URL, server and both iPXE class aliases; the role does not
contact Tinkerbell or control hardware/workflow arming.

The checked-in tests exercise profile selection, fallback and validation:

```sh
python -m unittest discover -s roles/dnsmasq/tests -v
```

When dnsmasq is installed, the legacy regression also validates the rendered
configuration using the actual daemon's syntax check without starting a service.
The [wire acceptance harness](tests/wire/README.md) verifies actual DHCP
OFFER/ACK boot fields and DNS on two isolated Linux VMs.

## Dependencies

## Example Playbook

[playbook.yml](playbook.yml)

## License

MIT

## Author Information

Larry Smith Jr.

- [@mrlesmithjr](https://twitter.com/mrlesmithjr)
- [mrlesmithjr@gmail.com](mailto:mrlesmithjr@gmail.com)
- [http://everythingshouldbevirtual.com](http://everythingshouldbevirtual.com)

<a href="https://www.buymeacoffee.com/mrlesmithjr" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" style="height: 60px !important;width: 217px !important;" ></a>

> NOTE: Repo has been created/updated using [https://github.com/mrlesmithjr/cookiecutter-ansible-role](https://github.com/mrlesmithjr/cookiecutter-ansible-role) as a template.
