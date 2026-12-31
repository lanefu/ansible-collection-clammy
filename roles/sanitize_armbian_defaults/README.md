# Sanitize Armbian defaults

Prepares a Debian-based Armbian installation for Clammy's wired router profile.
It installs `systemd-cron`, unmasks `systemd-networkd`, removes NetworkManager,
OpenVPN and wireless client packages, and removes the Armbian default Netplan
file. It also disables password authentication and root login in the primary
SSH server configuration before distribution-provided Include directives, and
validates the configuration before saving changes.

## Requirements

A Debian-based Armbian installation using systemd and OpenSSH. Run as root or
with privilege escalation. Ensure a working SSH key and management path that
does not depend on NetworkManager or the default Armbian Netplan file before
running this role. The optimization tasks require `community.general` on the
controller.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `disable_armbian_apt_repo` | `true` | Rename `armbian.list` to `armbian.list.disabled` if present |
| `enable_armbian_alternative_optimizations` | `true` | Install irqbalance and configure its systemd kernel-tunable override |

Setting either option to `false` skips the corresponding tasks. Existing
repository or irqbalance configuration is retained. The `harden` and `ssh`
tags select SSH hardening, while `optimize` and `irqbalance` select the
alternative optimization tasks.

## Example

```yaml
- hosts: routers
  become: true
  roles:
    - role: lanefu.clammy.sanitize_armbian_defaults
      disable_armbian_apt_repo: true
      enable_armbian_alternative_optimizations: false
```
