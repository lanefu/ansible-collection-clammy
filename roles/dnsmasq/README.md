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

### Optional Tinkerbell ARM64 UEFI boot

The role leaves existing DHCP boot responses in place unless at least one
reservation selects `boot_profile: tinkerbell`. Use a reviewed MAC and
reservation on the provisioning subnet, with a single explicit ingress
interface. In the example below the addresses are documentation fixtures.

```yaml
dnsmasq_tinkerbell_boot:
  interface: provisioning
  tftp_server: 192.0.2.10
  boot_file: snp-arm64.efi
  script_url: http://192.0.2.10:7080/ipxe/script/auto.ipxe
dnsmasq_dhcp_host_reservations:
  - name: board
    mac_address: ['02:00:00:00:00:01']
    address: 192.0.2.20
    lease_time: 4h
    boot_profile: tinkerbell
    ignore_client_id: true
```

The opt-in is persistent; Tinkerbell Hardware and Workflow arming control each
individual provisioning run. Both boot stages require the selected interface,
reservation MAC tag, and ARM64 UEFI architecture (DHCP option 93 value 11).
The first stage supplies the EFI filename and TFTP server; the second detects
iPXE's `iPXE` or Tinkerbell's `Tinkerbell` user class and returns the script URL.
Other requests receive the existing `dnsmasq_dhcp_boot` value. Set
`ignore_client_id: true` when the same device must retain its MAC-based lease
across boot stages with different DHCP client identifiers.

Remove `boot_profile` from the reservation to withdraw PXE eligibility while
keeping the normal IP and hostname. No changes to DHCP are needed between
provisioning runs with the same enrolled identity. Keep existing local boot as
the normal firmware preference; validate one-shot network boot and fallback on
your board. Configure Tinkerbell with its DHCP server disabled when this role
owns addressing.

Run the offline template regression checks with Python, Jinja2 and PyYAML:

```sh
python roles/dnsmasq/tests/test_tinkerbell_config.py
```

When dnsmasq is installed, the tests also syntax-check the rendered config
without starting a service. The role validates the enabled profile's complete
configuration before installing the template. Review the router-specific
configuration and run targeted Ansible check/diff before application.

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

For a reviewed U-Boot ARM64 target, set `native_pxe: true` on its Tinkerbell
reservation to route the initial `U-Boot.armv8` PXELinux probe to the local
TFTP server. Only enrolled MACs on the profile interface match; subsequent
ARM64 EFI and iPXE stages retain their existing rules.
