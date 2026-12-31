# CPU performance policy

This role installs a small systemd oneshot service and helper script in
`/usr/local/bin` that apply a CPU frequency governor and optional
governor-specific settings. It is opt-in. A false
`cpu_performance_enabled` leaves the host untouched.

The service validates that the requested governor is available for every
cpufreq policy before changing policy values. Governor-specific settings are
written under `/sys/devices/system/cpu/cpufreq/<governor>/` after policies are
set. The role enables and starts `cpu-performance.service` during an Ansible
run. The oneshot exits back to inactive after applying the settings, so a
later Ansible run reapplies them. The same unit applies the policy at boot.

## Requirements

A Linux host with systemd and a kernel exposing cpufreq policies. The unit
checks for CPU frequency control before starting, so a guest without cpufreq
will skip runtime application. Ansible requires privilege escalation.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `cpu_performance_enabled` | `false` | Install and enable the boot-time unit |
| `cpu_performance_governor` | `ondemand` | Governor applied to each CPU policy |
| `cpu_performance_governor_settings` | `{}` | Sysfs setting names and values for that governor |

Example for a host whose kernel exposes the `ondemand` governor:

```yaml
cpu_performance_enabled: true
cpu_performance_governor: ondemand
cpu_performance_governor_settings:
  up_threshold: 50
  sampling_rate: 20000
  sampling_down_factor: 10
  io_is_busy: 1
```

This role manages CPU frequency policy only. It does not pin IRQs, tune network
queues, change qdiscs, or configure firewall offload.
