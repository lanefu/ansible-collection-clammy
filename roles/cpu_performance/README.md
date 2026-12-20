# CPU performance policy

This role installs a small systemd oneshot service that applies a CPU
frequency governor and optional governor-specific settings at boot. It is
opt-in. A false `cpu_performance_enabled` leaves the host untouched.

The service validates that the requested governor is available for every
cpufreq policy before changing policy values. Governor-specific settings are
written under `/sys/devices/system/cpu/cpufreq/<governor>/` after policies are
set. The role enables `cpu-performance.service` but does not start it during an
Ansible run, so adding the role does not change the live CPU policy
immediately.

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
