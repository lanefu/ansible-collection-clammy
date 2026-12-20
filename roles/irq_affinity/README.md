# IRQ affinity policy

This opt-in role pins IRQs whose `/proc/interrupts` rows contain configured
interface names. It uses `smp_affinity_list` CPU lists and fails if an
interface has no matching IRQ or the kernel does not accept a requested list.
The helper retries briefly at boot while device IRQs appear.

The role disables and stops `irqbalance` by default when enabled, because the
daemon can undo explicit IRQ placement. It installs and enables a systemd
oneshot unit and also starts it during an Ansible run. `irq_affinity_enabled`
defaults to false, so hosts without an explicit policy remain untouched.

```yaml
irq_affinity_enabled: true
irq_affinity_devices:
  wan: "3"
  lan1: "2"
  lan2: "1"
```

This role manages IRQ placement and irqbalance only. It does not change
coalescing, ring sizes, offloads, qdiscs, or interface queue settings.
