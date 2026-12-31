# Foomuuri role

This role installs Foomuuri and renders its zone, policy, macro, template, and
NAT configuration. The role runs `foomuuri check` after rendering, before the
service reload handler or activation. The reload handler also validates the
configuration before loading it, including when forced handlers run after a
failed task.

## Raw nftables drop-ins

`foomuuri_raw_nft_files` lets a playbook render or remove raw nftables drop-ins
under `foomuuri_conf_dir`. It defaults to an empty list, so existing role users
and manually managed files are unaffected unless a host opts in. Each entry
has a filename, raw `content` for `state: present`, and an optional state:

```yaml
foomuuri_raw_nft_files:
  - name: flowtable-forward.nft
    content: |
      flowtable router_ft {
          hook ingress priority 0
          devices = { wan, lan1, lan2, bond0 }
      }
      chain fastpath_setup {
          type filter hook forward priority 1; policy accept;
          ct state established ip protocol { tcp, udp } counter flow add @router_ft
      }
  - name: mss-clamp.nft
    content: |
      chain forwarded_mss_clamp {
          type filter hook forward priority 1; policy accept;
          tcp flags syn tcp option maxseg size set 1452 counter
      }
  - name: retired-rules.nft
    state: absent
```

The filename must be a single `.nft` basename. Template changes notify the
role's reload handler, which runs after native validation. Removal is explicit.
Entries omitted from the list are left alone. Files default to owner/group `root` and
mode `0600`; the `foomuuri_raw_nft_file_owner`, `_group`, and `_mode` variables
can override those defaults. Removal does not archive files. Preserve any
existing file separately before applying an absent entry.

Foomuuri 0.27, including the package installed on clammy-ng, supports raw
`*.nft` files. Its native `foomuuri { flowtable ... }` option was added in
upstream 0.33, so this raw drop-in interface remains compatible with 0.27 and
does not write newer configuration syntax into `foomuuri.conf`.

## Role variables

Other variables, including `foomuuri_conf_dir`, `foomuuri_networks`,
`foomuuri_zone_policy`, `foomuuri_templates`, `foomuuri_macros`, and
`foomuuri_nat`, are defined in `defaults/main.yml` and used by the
corresponding templates.

`foomuuri_start_allowed` defaults to `false`. Package installation is prevented
from starting the firewall before configuration is rendered. When enabled, the
role validates configuration before loading it and ensures the service
is enabled and started. A false value leaves the current service state alone.

`foomuuri_nat` defaults to empty `snat` and `dnat` lists. Supply a list of
native Foomuuri rules for each direction when translation is required.

Use the role tag `foomuuri_config` to render and validate configuration on an
existing installation, then reload if changed. This skips package installation
and the service enablement task. Set `foomuuri_start_allowed` explicitly if the
reload may activate the service.

## Example playbook

```yaml
- hosts: routers
  become: true
  roles:
    - role: lanefu.clammy.foomuuri
      foomuuri_start_allowed: false
      foomuuri_networks:
        lan:
          interface: eth1
          zone: internal
        wan:
          interface: eth0
          zone: public
        dmz:
          interface: eth2
          zone: dmz
```

Adapt the default policies, interfaces and NAT rules to the actual router before
permitting service activation. Refer to [Foomuuri's configuration wiki](https://github.com/FoobarOy/foomuuri/wiki)
for native policy syntax.
