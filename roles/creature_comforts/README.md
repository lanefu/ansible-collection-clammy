# Creature comforts

Installs router administration packages and helper scripts. Optionally installs
Podman and sets up a dedicated default bridge network.

## Requirements

A Debian-based system with APT. Packages listed in the defaults must be
available from the configured repositories. Podman support requires the
`containers.podman`, `community.general`, and `ansible.utils` collections on
the controller, including the Python `netaddr` dependency for Subnet/IP filters.
Run the role as root or with privilege escalation.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `comforts_packages_deps` | `jq`, `bat`, `ripgrep` | Utility dependencies |
| `comforts_packages_bandwith` | `vnstat`, `bmon`, `iftop` | Bandwidth monitoring packages |
| `comforts_packages_network_utils` | `dnsutils`, `mtr-tiny`, `gping`, `iproute2` | Network tools |
| `comforts_packages_misc` | `btop` | Other utilities |
| `comforts_packages_reporting` | `fwlogwatch` | Firewall reporting tools |
| `comforts_packages_all` | Combined package lists above | Packages to install |
| `comforts_scripts_dhcp` | `clammy_leases.sh`, `firewall_report_wan_sample.sh`, `cpu_governor_control.sh` | Router helper scripts |
| `comforts_scripts_podman_apps` | `rustnet_wrapper.sh` | Container helper scripts |
| `comforts_scripts_all` | Combined script lists above | Scripts to install from role files |
| `comforts_scripts_install_dir` | `/usr/local/bin` | Directory for helper scripts |
| `comforts_use_podman` | `false` | Install and configure Podman |
| `comforts_packages_podman` | `podman`, `uidmap`, `passt` | Podman packages |
| `comforts_podman_bridge_name` | `clammy_podman0` | Host bridge interface name |
| `comforts_podman_address_summarized` | `172.30.0.1/24` | Bridge address and prefix |
| `comforts_podman_subnet` | Derived from bridge address | Container subnet |
| `comforts_podman_gateway` | Derived from bridge address | Container gateway address |

The `comforts_packages_bandwith` spelling is retained for inventory compatibility.
With Podman enabled, the role creates `clammy_podman_net` and sets it as the
default in `/etc/containers/containers.conf`. Setting `comforts_use_podman: false`
skips these tasks. Existing Podman configuration and networks are retained.

## Example

```yaml
- hosts: routers
  become: true
  roles:
    - role: lanefu.clammy.creature_comforts
      comforts_use_podman: true
      comforts_podman_address_summarized: 172.30.0.1/24
```
