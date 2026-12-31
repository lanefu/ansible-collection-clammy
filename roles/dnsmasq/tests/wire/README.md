# DHCP wire acceptance

Run these tests on two disposable Linux VMs with two isolated layer-2 networks
and separate management networking. The two dedicated lab bridges must not
attach to any production network or VLAN trunk.

| NIC | Server | Client |
| --- | --- | --- |
| lan | 198.18.31.1/24 | 198.18.31.2/24 |
| alt | 198.18.32.1/24 | 198.18.32.2/24 |
| wan | management | management |

The role fixture binds the lab NICs only, explicitly excludes `wan`, uses
DNS port 1053, disables TFTP and leaves systemd-resolved alone. Its DHCP
range on each lab network is .100 through .199. The synthetic boot-server
addresses are expected DHCP reply fields; these tests do not contact any
TFTP or HTTP provisioning service.

## Run the fixture and client

Create an inventory group named `dnsmasq_wire_server` containing only the
disposable server VM. Its hostname must match `router-test-<number>`. The
playbook verifies its lab interface addresses and management separation before
running the collection role.

From this directory, with the candidate collection on the controller's Ansible
collection path, run each scenario. For example:

```sh
ansible-playbook -i inventory.ini run_role.yml \
    -e @common.yml -e @legacy-profile.yml -e @legacy.yml
```

Install the Debian `python3-scapy` package on the client VM, copy
`dhcp_acceptance.py` to that VM's `/tmp`, and run as root:

```sh
sudo /usr/bin/python3 /tmp/dhcp_acceptance.py legacy
```

Load the extra-vars files in the order shown in the table. `common.yml`
clears previous profile definitions and enrollment for each run. The following
overlays change only the data under test.

| Client mode | Extra-vars files after common.yml | Scenario |
| --- | --- | --- |
| legacy | legacy-profile.yml, legacy.yml | Existing Tinkerbell interface and per-host native opt-in |
| generic | generic-profiles.yml, generic.yml | Same Tinkerbell behavior via generic profile, plus an x64 provider |
| unused | generic-profiles.yml | Generic profiles defined but no enrolled reservations |
| legacy-unused | legacy-profile.yml | Legacy Tinkerbell profile defined but no enrolled reservations |
| no-boot | generic-profiles.yml, generic.yml, no-boot.yml | Generic profiles active, unmatched fallback omitted |
| ordinary | no-boot.yml | No profile data, DHCP enabled, fallback omitted |
| dns-only | dns-only.yml | DNS works and DHCP is disabled |

For example, the no-boot scenario is:

```sh
ansible-playbook -i inventory.ini run_role.yml \
    -e @common.yml -e @generic-profiles.yml -e @generic.yml -e @no-boot.yml
```

```sh
sudo /usr/bin/python3 /tmp/dhcp_acceptance.py no-boot
```

## Coverage

The client verifies the two test-only NIC addresses and absence of default
routes on them. It sends DHCP DISCOVER followed by DHCP REQUEST and receives
OFFER and ACK messages. It validates DHCP server identifier and source IP,
lease address, boot filename and next-server. It decodes both BOOTP fields
and DHCP options 66/67, including option overload. One case requests options
66/67 explicitly; the others exercise usual BOOTP fields. It also checks
the DNS fixture on both lab NICs.

The matrix covers a reserved MAC across multiple firmware client identifiers,
both iPXE user classes, native U-Boot opt-in, architecture mismatch and absence,
wrong ingress in both directions, unenrolled requests, ordinary static leases,
a separate provider, disabled profile data, and the legacy and omitted
fallback. Dynamic leases must remain in the pool for their ingress network.

A DNS-only run sends one DHCP DISCOVER per lab NIC and requires no matching
response. No packet probe sends on management interfaces. Tinkerbell workflows
and production router configuration are outside these tests.
