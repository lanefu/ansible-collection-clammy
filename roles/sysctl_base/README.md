# Base router sysctl settings

Configures and persists Linux IPv4 and IPv6 forwarding and IPv4 martian
logging. Additional kernel settings can be provided as a dictionary. The
role applies settings to the running kernel as well as the sysctl configuration
file.

## Requirements

A Linux host with writable sysctl parameters and the `ansible.posix` collection
on the controller. Run the role as root or with privilege escalation. Any
kernel modules required by extra settings must be loaded first.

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
```
