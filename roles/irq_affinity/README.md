# IRQ affinity policy

This opt-in role pins IRQs whose `/proc/interrupts` rows contain configured
interface names. It uses `smp_affinity_list` CPU lists and fails if an
interface has no matching IRQ or the kernel does not accept a requested list.
The helper retries briefly at boot while device IRQs appear.

The role leaves `irqbalance` alone by default. Enabling IRQ pinning requires
the host to also explicitly set `irq_affinity_disable_irqbalance: true`; the
role then stops and disables the daemon so it cannot undo the configured
placement. It installs and enables a systemd oneshot unit and also starts it
during an Ansible run. `irq_affinity_enabled` defaults to false, so hosts
without an explicit policy retain their normal distribution behavior.

## Requirements

Linux with systemd, writable IRQ affinity files, interface names appearing in
`/proc/interrupts`, and an installed irqbalance service. Ansible requires
privilege escalation.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `irq_affinity_enabled` | `false` | Install and enable the boot-time unit |
| `irq_affinity_devices` | `{}` | Mapping of interface names to CPU lists, such as `"0,2-3"` |
| `irq_affinity_disable_irqbalance` | `false` | Required explicit consent to disable irqbalance |

```yaml
irq_affinity_enabled: true
irq_affinity_devices:
  wan: "3"
  lan1: "2"
  lan2: "1"
irq_affinity_disable_irqbalance: true
```

This role manages IRQ placement and irqbalance only. It does not change
coalescing, ring sizes, offloads, qdiscs, or interface queue settings.
