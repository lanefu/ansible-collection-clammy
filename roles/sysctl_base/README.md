# Base router sysctl settings

Configures and persists Linux IPv4 and IPv6 forwarding and IPv4 martian
logging. Additional kernel settings can be provided as a dictionary. The
role applies settings to the running kernel as well as the sysctl configuration
file.

## Requirements

A Linux host with writable sysctl parameters and the `ansible.posix` collection
on the controller. Run the role as root or with privilege escalation. Any
kernel modules required by extra settings must be loaded first. The optional
`sysctl_base_modules` list requires `community.general` and systemd, and
loads those modules before applying sysctl settings. A nonempty list also
manages `/etc/modules-load.d/90-clammy-sysctl.conf` so the modules are
available to systemd-sysctl at boot. An empty list skips module management.

Managed settings are written to `/etc/sysctl.d/99-clammy-base.conf` for boot
persistence. The role migrates keys it manages from a regular legacy
`/etc/sysctl.conf` file after the new configuration is in place; other
entries remain intact.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `sysctl_base_enable_ip4_forwarding` | `true` | Enable IPv4 forwarding |
| `sysctl_base_enable_ip6_forwarding` | `true` | Enable IPv6 forwarding |
| `sysctl_base_ip4_log_martians` | `true` | Enable IPv4 martian logging for all and new interfaces |
| `sysctl_base_modules` | `[]` | Kernel modules to load and persist before applying sysctl settings |
| `sysctl_base_extra_settings` | `{}` | Additional sysctl names and values, overriding base values for matching keys |

Omitting a previously configured extra setting leaves its existing sysctl
entry in place.

## Example

```yaml
- hosts: routers
  become: true
  roles:
    - role: lanefu.clammy.sysctl_base
      sysctl_base_enable_ip6_forwarding: false
      sysctl_base_extra_settings:
        net.core.netdev_budget: '600'
        net.netfilter.nf_conntrack_udp_timeout: '60'
      sysctl_base_modules:
        - nf_conntrack
```

## Reboot acceptance

On a disposable systemd Linux guest named `router-test-<number>` with the
`nf_conntrack` kernel module available, create an inventory group named
`sysctl_base_reboot_test` containing only that guest. Run:

```sh
ansible-playbook -i inventory.ini roles/sysctl_base/tests/reboot.yml
```

The test applies the role, reboots the guest, and verifies module and sysctl
state directly after boot. A fresh guest with conntrack initially unloaded
exercises the module-loading path as well.
