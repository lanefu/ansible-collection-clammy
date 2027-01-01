# Per-interface network tuning

This opt-in role applies host-specific NIC settings during Ansible runs and at
boot. Each interface has its own settings for rings, offloads, TX coalescing,
root qdisc, and transmit queue length. It leaves unspecified settings alone
and checks current state before writing rings, offloads, or qdiscs to avoid
unnecessary resets.

The role requires `ethtool`, `ip`, and `tc` to already be installed. It does
not install packages or change IRQ affinity, firewall rules, routes, or bond
configuration. `network_tuning_enabled` defaults to false.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `network_tuning_enabled` | `false` | Install and enable the boot-time unit |
| `network_tuning_interfaces` | `{}` | Mapping of interface names to optional settings shown below |

Each interface may independently specify `rings.rx`, `rings.tx`,
`offloads.gro`, `offloads.gso`, `offloads.tso`, `coalesce.tx_usecs`,
`qdisc`, and `txqueuelen`. Ring sizes and queue lengths must be positive
integers. Offloads accept booleans or `on` / `off`, and TX coalescing accepts
nonnegative integers (microseconds). The selected device must support each
requested setting.

The unit requires Linux with systemd. Ansible requires privilege escalation.

```yaml
network_tuning_enabled: true
network_tuning_interfaces:
  wan:
    rings: { rx: 1024, tx: 1024 }
    offloads: { tso: "off", gso: "off", gro: "off" }
    coalesce: { tx_usecs: 5000 }
    qdisc: fq_codel
    txqueuelen: 1000
  lan1:
    rings: { rx: 256, tx: 256 }
    offloads: { tso: "off", gso: "off", gro: "off" }
  lan2:
    rings: { rx: 256, tx: 256 }
    offloads: { tso: "off", gso: "off", gro: "off" }
```

Set `network_tuning_unsteered_interfaces` to explicitly disable RPS CPU
masks, per-queue RFS flow counts, and available XPS CPU/RX queue masks.
The default empty list leaves queue steering unmanaged. Missing or
unsupported attributes are skipped where the kernel does not provide
a usable interface. A boot-time apply handles existing devices; exact-name
udev add/move rules handle delayed creation and recreation, including
WireGuard tunnels. The global RFS socket table size remains unmanaged.

```yaml
network_tuning_unsteered_interfaces:
  - wan
  - lan1
  - lan2
  - backhaul0
```
