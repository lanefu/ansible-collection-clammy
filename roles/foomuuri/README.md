# Foomuuri role

This role installs Foomuuri and renders its zone, policy, macro, template, and
NAT configuration. Generated configuration changes run `foomuuri check` before
the service reload handler.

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
role's existing validation and reload handlers. Removal is explicit; entries
omitted from the list are left alone. Files default to owner/group `root` and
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
