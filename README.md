# Ansible Collection - lanefu.clammy

roles, plugins, etc for [clammy-ng linux based router config](https://github.com/lanefu/clammy-ng)

The preference is to use off-the-shelf roles. This repo contains custom roles, and some forks of roles with bug fixes.
They may be removed as bugfixes are upstreamed.

## filters

interface_by_zone -- used for parsing foomuuri_networks into pleasant format

## roles

### custom

See each role README for requirements, inventory variables and examples.

- creature_comforts -- extra packages and scripts for router related things in user space
- foomuuri -- install, configure, manage, foomuuri zone-based-firewall for nftables
- cpu_performance -- optional systemd startup policy for a host-specific CPU governor and curve
- irq_affinity -- optional systemd startup policy for measured network IRQ CPU placement
- network_tuning -- optional per-interface NIC settings applied at boot and during Ansible runs
- sanitize_armbian_defaults -- adjustments meant for armbian based systems
- sysctl_base -- enable ip forwarding etc

### forks

Huge shoutout to mrlesmithjr. His roles are awesome. I've sent tweaks back to him. some have been accepted.

- dnsmasq -- mrlesmithjr's dnsmasq
- frr -- mrlesmithjr's frrouting
- netplan -- mrlesmithjr's netplan roles
- inadyn -- mivek's inadyn dynamic dns client role
- unbound -- aruhier - unbound dns resolver role
- chrony -- Frzk's role, vendored and extended for collection-owned refclock and systemd options
