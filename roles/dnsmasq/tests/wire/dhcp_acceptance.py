#!/usr/bin/env python3
"""Send and verify IPv4 DHCP exchanges on the isolated DHCP test VM LANs."""
import argparse
import ipaddress
import json
import os
import secrets
import socket
import struct
import subprocess
from dataclasses import dataclass

from scapy.all import DNS, DNSQR, Ether, IP, UDP, Raw, conf, sendp, sniff

# Only these explicitly numbered lab NICs may carry test packets.
LABS = {
    'lan': ('198.18.31.1', '198.18.31.2'),
    'alt': ('198.18.32.1', '198.18.32.2'),
}
MAC_A = '02:00:00:31:00:aa'
MAC_B = '02:00:00:32:00:bb'
MAC_C = '02:00:00:31:00:cc'
MAC_D = '02:00:00:32:00:dd'
UNKNOWN_LAN = '02:00:00:31:00:ee'
UNKNOWN_ALT = '02:00:00:32:00:ee'
ARM_TFTP = '198.18.31.10'
X64_TFTP = '198.18.32.10'
SCRIPT_URL = 'http://198.18.31.10:7080/ipxe/script/auto.ipxe'
FALLBACK_FILE = 'legacy.0'
FALLBACK_SERVER = '198.18.31.1'
ZERO_IP = '0.0.0.0'
BROADCAST = 'ff:ff:ff:ff:ff:ff'
COOKIE = bytes.fromhex('63825363')
BOOTP_HEADER = struct.Struct('!BBBBIHH4s4s4s4s16s64s128s')
DHCP_DISCOVER = 1
DHCP_OFFER = 2
DHCP_REQUEST = 3
DHCP_ACK = 5
DHCP_NAK = 6


@dataclass(frozen=True)
class Case:
    name: str
    interface: str
    mac: str
    address: str | None
    architecture: int | None = None
    user_class: str | None = None
    vendor_class: str | None = None
    client_id: bytes | None = None
    profile: str | None = None
    filename: str | None = None
    next_server: str | None = None
    request_boot_options: bool = False


# An explicit expectation matrix, independent of the role's rule evaluation.
# None address indicates a normal lease from the correct dynamic pool.
CASES = [
    Case('A EFI first', 'lan', MAC_A, '198.18.31.20', 11,
         profile='tinkerbell', filename='snp-arm64.efi', next_server=ARM_TFTP,
         client_id=b'\x00first-firmware'),
    Case('A iPXE second', 'lan', MAC_A, '198.18.31.20', 11, 'iPXE',
         profile='tinkerbell', filename=SCRIPT_URL, next_server=LABS['lan'][0],
         client_id=b'\x00second-firmware'),
    Case('A Tinkerbell user class', 'lan', MAC_A, '198.18.31.20', 11, 'Tinkerbell',
         profile='tinkerbell', filename=SCRIPT_URL, next_server=LABS['lan'][0]),
    Case('A requests options 66 and 67', 'lan', MAC_A, '198.18.31.20', 11,
         profile='tinkerbell', filename='snp-arm64.efi', next_server=ARM_TFTP,
         request_boot_options=True),
    Case('A unrelated user class still EFI', 'lan', MAC_A, '198.18.31.20', 11, 'other',
         profile='tinkerbell', filename='snp-arm64.efi', next_server=ARM_TFTP),
    Case('A opt-in native U-Boot', 'lan', MAC_A, '198.18.31.20',
         vendor_class='U-Boot.armv8', profile='tinkerbell',
         filename='pxelinux.0', next_server=ARM_TFTP),
    Case('A EFI beats native vendor', 'lan', MAC_A, '198.18.31.20', 11,
         vendor_class='U-Boot.armv8', profile='tinkerbell',
         filename='snp-arm64.efi', next_server=ARM_TFTP),
    Case('A second stage beats native vendor', 'lan', MAC_A, '198.18.31.20',
         11, 'iPXE', 'U-Boot.armv8', profile='tinkerbell',
         filename=SCRIPT_URL, next_server=LABS['lan'][0]),
    Case('A x64 architecture cannot select ARM', 'lan', MAC_A, '198.18.31.20', 9),
    Case('A missing architecture', 'lan', MAC_A, '198.18.31.20'),
    Case('A iPXE without ARM must not native boot', 'lan', MAC_A, '198.18.31.20',
         user_class='iPXE', vendor_class='U-Boot.armv8'),
    Case('B EFI on overridden ingress', 'alt', MAC_B, '198.18.32.20', 11,
         profile='tinkerbell', filename='snp-arm64.efi', next_server=ARM_TFTP),
    Case('B iPXE on overridden ingress', 'alt', MAC_B, '198.18.32.20', 11, 'iPXE',
         profile='tinkerbell', filename=SCRIPT_URL, next_server=LABS['alt'][0]),
    Case('B native vendor without opt-in', 'alt', MAC_B, '198.18.32.20',
         vendor_class='U-Boot.armv8'),
    Case('C ordinary reservation sees no special boot', 'lan', MAC_C, '198.18.31.21',
         11, 'Tinkerbell', 'U-Boot.armv8'),
    Case('D other provider x64', 'alt', MAC_D, '198.18.32.21', 9,
         profile='other-provider', filename='lab-x64.efi', next_server=X64_TFTP),
    Case('D other provider cannot select Tinkerbell', 'alt', MAC_D, '198.18.32.21',
         11, 'iPXE'),
    Case('Unknown MAC cannot select Tinkerbell', 'lan', UNKNOWN_LAN, None,
         11, 'Tinkerbell', 'U-Boot.armv8'),
    Case('Unknown MAC cannot select other provider', 'alt', UNKNOWN_ALT, None, 9),
    Case('A EFI on B ingress', 'alt', MAC_A, None, 11),
    Case('A second stage on B ingress', 'alt', MAC_A, None, 11, 'iPXE'),
    Case('A native on B ingress', 'alt', MAC_A, None, vendor_class='U-Boot.armv8'),
    Case('B EFI on A ingress', 'lan', MAC_B, None, 11),
    Case('D other provider on wrong ingress', 'lan', MAC_D, None, 9),
]


@dataclass(frozen=True)
class Reply:
    message_type: int
    address: str
    server_identifier: str
    siaddr: str
    bootp_file: str
    bootp_server_name: str
    option_66: str
    option_67: str

    @property
    def filename(self):
        return self.option_67 or self.bootp_file

    @property
    def next_server(self):
        if self.siaddr != ZERO_IP:
            return self.siaddr
        return self.option_66 or ZERO_IP


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def check_lab_interfaces():
    for interface, (_server_address, client_address) in LABS.items():
        output = subprocess.check_output(
            ['ip', '-j', 'address', 'show', 'dev', interface], text=True
        )
        devices = json.loads(output)
        require(len(devices) == 1, f'Expected exactly one device {interface}')
        device = devices[0]
        ipv4 = [
            (address['local'], address['prefixlen'])
            for address in device['addr_info'] if address['family'] == 'inet'
        ]
        require(ipv4 == [(client_address, 24)],
                f'Unsafe interface {interface}: expected {client_address}/24, got {ipv4}')
        routes = json.loads(subprocess.check_output(
            ['ip', '-j', 'route', 'show', 'dev', interface], text=True
        ))
        require(not any(route.get('dst') == 'default' for route in routes),
                f'Refusing DHCP probes on {interface}: has default route')


def wire_option(code, value):
    """Encode one DHCP option with its length."""
    return bytes((code, len(value))) + value


def client_packet(case, xid, message_type, offer=None):
    mac = bytes.fromhex(case.mac.replace(':', ''))
    header = BOOTP_HEADER.pack(
        1, 1, 6, 0, xid, 0, 0x8000,
        bytes(4), bytes(4), bytes(4), bytes(4),
        mac.ljust(16, b'\0'), bytes(64), bytes(128)
    )
    options = [wire_option(53, bytes((message_type,)))]
    if offer is not None:
        options.extend([
            wire_option(50, socket.inet_aton(offer.address)),
            wire_option(54, socket.inet_aton(offer.server_identifier)),
        ])
    options.append(wire_option(61, case.client_id or b'\x01' + mac))
    requested = [1, 3, 6, 15, 51, 54]
    if case.request_boot_options:
        requested.extend([66, 67])
    options.append(wire_option(55, bytes(requested)))
    options.append(wire_option(57, struct.pack('!H', 576)))
    if case.architecture is not None:
        options.append(wire_option(93, struct.pack('!H', case.architecture)))
    if case.user_class:
        value = case.user_class.encode('ascii')
        # RFC 3004 user classes are a series of counted strings.
        options.append(wire_option(77, bytes((len(value),)) + value))
    if case.vendor_class:
        options.append(wire_option(60, case.vendor_class.encode('ascii')))
    payload = header + COOKIE + b''.join(options) + b'\xff'
    # BOOTP-compatible clients send at least 300 bytes of UDP payload.
    payload = payload.ljust(300, b'\0')
    return (
        Ether(src=case.mac, dst=BROADCAST)
        / IP(src=ZERO_IP, dst='255.255.255.255')
        / UDP(sport=68, dport=67)
        / Raw(payload)
    )


def parse_options(payload, options):
    offset = 0
    while offset < len(payload):
        code = payload[offset]
        offset += 1
        if code == 255:
            break
        if code == 0:
            continue
        require(offset < len(payload), f'Truncated DHCP option {code} length')
        length = payload[offset]
        offset += 1
        require(offset + length <= len(payload), f'Truncated DHCP option {code} contents')
        options[code] = options.get(code, b'') + payload[offset:offset + length]
        offset += length


def text_field(payload):
    return payload.split(b'\0', maxsplit=1)[0].decode('ascii')


def parse_reply(payload):
    require(len(payload) >= BOOTP_HEADER.size + 4, 'Truncated DHCP reply')
    header = BOOTP_HEADER.unpack_from(payload)
    require(header[0] == 2 and header[1] == 1 and header[2] == 6,
            'Reply is not Ethernet BOOTP')
    require(payload[BOOTP_HEADER.size:BOOTP_HEADER.size + 4] == COOKIE,
            'Missing DHCP magic cookie')
    options = {}
    parse_options(payload[BOOTP_HEADER.size + 4:], options)
    # DHCP option 52 can replace the file and/or sname fields with options.
    overload = options.get(52, b'\0')[0]
    server_name, boot_file = header[12], header[13]
    if overload & 1:
        parse_options(boot_file, options)
        boot_file = b''
    if overload & 2:
        parse_options(server_name, options)
        server_name = b''
    require(53 in options and len(options[53]) == 1, 'No valid DHCP message type')
    require(54 in options and len(options[54]) == 4, 'No valid DHCP server identifier')
    return Reply(
        message_type=options[53][0],
        address=socket.inet_ntoa(header[8]),
        server_identifier=socket.inet_ntoa(options[54]),
        siaddr=socket.inet_ntoa(header[9]),
        bootp_file=text_field(boot_file),
        bootp_server_name=text_field(server_name),
        option_66=text_field(options.get(66, b'')),
        option_67=text_field(options.get(67, b'')),
    )


def matches_reply(packet, xid, mac):
    if UDP not in packet or packet[UDP].sport != 67 or packet[UDP].dport != 68:
        return False
    payload = bytes(packet[UDP].payload)
    if len(payload) < BOOTP_HEADER.size:
        return False
    header = BOOTP_HEADER.unpack_from(payload)
    return header[0] == 2 and header[4] == xid and header[11][:6] == mac


def exchange(case, xid, message_type, timeout, offer=None):
    packet = client_packet(case, xid, message_type, offer)
    mac = bytes.fromhex(case.mac.replace(':', ''))
    # Open the receive socket before transmitting. Filtering by transaction ID
    # and chaddr avoids accepting a DHCP packet for another test client.
    replies = sniff(
        iface=case.interface, timeout=timeout, count=1,
        lfilter=lambda reply: matches_reply(reply, xid, mac),
        started_callback=lambda: sendp(packet, iface=case.interface, verbose=False),
    )
    if not replies:
        return None
    response = replies[0]
    result = parse_reply(bytes(response[UDP].payload))
    expected_server = LABS[case.interface][0]
    require(result.server_identifier == expected_server,
            f'Unexpected DHCP server {result.server_identifier} on {case.interface}')
    require(IP in response and response[IP].src == expected_server,
            f'DHCP response sourced from {response[IP].src}, expected {expected_server}')
    return result


def expected_boot(case, mode):
    enabled = set()
    if mode == 'legacy':
        enabled = {'tinkerbell'}
    elif mode in ('generic', 'no-boot'):
        enabled = {'tinkerbell', 'other-provider'}
    if case.profile in enabled:
        return case.filename, case.next_server
    if mode in ('ordinary', 'no-boot'):
        return '', None
    return FALLBACK_FILE, FALLBACK_SERVER


def verify_reply(reply, case, expected_type, mode):
    require(reply.message_type == expected_type,
            f'Expected DHCP type {expected_type}, received {reply.message_type}')
    server = LABS[case.interface][0]
    if case.address:
        require(reply.address == case.address,
                f'Expected fixed lease {case.address}; got {reply.address}')
    else:
        offered = ipaddress.IPv4Address(reply.address)
        network = ipaddress.IPv4Network(f'{server}/24', strict=False)
        require(offered in network and 100 <= int(offered) % 256 <= 199,
                f'Dynamic lease {offered} outside {network} pool .100-.199')
    expected_file, expected_next_server = expected_boot(case, mode)
    require(reply.filename == expected_file,
            f'Expected filename {expected_file!r}; got {reply.filename!r}')
    if reply.option_67 and reply.bootp_file:
        require(reply.option_67 == reply.bootp_file, 'Conflicting DHCP and BOOTP filenames')
    if expected_next_server is None:
        require(not reply.option_66 and reply.siaddr in (ZERO_IP, server),
                f'No-boot reply unexpectedly directs client to {reply.next_server}')
    else:
        require(reply.next_server == expected_next_server,
                f'Expected next server {expected_next_server}; got {reply.next_server}')
    return reply


def verify_dhcp_case(case, mode, timeout):
    xid = secrets.randbits(32)
    offer = exchange(case, xid, DHCP_DISCOVER, timeout)
    require(offer is not None, 'No matching DHCP OFFER received')
    verify_reply(offer, case, DHCP_OFFER, mode)
    ack = exchange(case, xid, DHCP_REQUEST, timeout, offer)
    require(ack is not None, 'No matching DHCP ACK received')
    require(ack.message_type != DHCP_NAK, 'Server returned DHCP NAK')
    verify_reply(ack, case, DHCP_ACK, mode)
    require(ack.address == offer.address,
            f'ACK address {ack.address} differs from offered {offer.address}')
    print(
        f'PASS {case.name}: OFFER/ACK {ack.address}, '
        f'file={ack.filename!r}, next_server={ack.next_server}, '
        f'BOOTP file={ack.bootp_file!r}, siaddr={ack.siaddr}, '
        f'opt66={ack.option_66!r}, opt67={ack.option_67!r}',
        flush=True,
    )


def verify_dns(interface, timeout):
    server, client = LABS[interface]
    query = DNS(
        id=secrets.randbits(16), rd=1,
        qd=DNSQR(qname='check.emp301.test', qtype='A')
    )
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as connection:
        connection.settimeout(timeout)
        connection.bind((client, 0))
        connection.sendto(bytes(query), (server, 1053))
        payload, source = connection.recvfrom(4096)
    reply = DNS(payload)
    require(source == (server, 1053), f'DNS answer from unexpected source {source}')
    require(reply.id == query.id and reply.qr == 1 and reply.rcode == 0 and reply.ancount >= 1,
            f'Invalid DNS response on {interface}: {reply.summary()}')
    answers = [reply.an[index].rdata for index in range(reply.ancount) if reply.an[index].type == 1]
    require('198.18.31.1' in answers, f'Missing expected DNS address: {answers}')
    print(f'PASS DNS on {interface}: {answers}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['legacy', 'generic', 'unused', 'legacy-unused',
                                         'no-boot', 'ordinary', 'dns-only'])
    parser.add_argument('--timeout', type=float, default=4.0)
    args = parser.parse_args()
    require(os.geteuid() == 0, 'Root privileges are needed for DHCP link-layer probes')
    require(args.timeout > 0, 'Timeout must be positive')
    check_lab_interfaces()
    conf.verb = 0
    for interface in LABS:
        verify_dns(interface, args.timeout)
    if args.mode == 'dns-only':
        for interface, mac in [('lan', UNKNOWN_LAN), ('alt', UNKNOWN_ALT)]:
            case = Case('DHCP disabled', interface, mac, None, 11, 'iPXE', 'U-Boot.armv8')
            response = exchange(case, secrets.randbits(32), DHCP_DISCOVER, args.timeout)
            require(response is None, f'Unexpected DHCP response on DNS-only {interface}: {response}')
            print(f'PASS DNS-only {interface}: no DHCP response', flush=True)
        print('PASS DNS-only: 2 DNS answers and 2 no-DHCP checks', flush=True)
        return
    for case in CASES:
        try:
            verify_dhcp_case(case, args.mode, args.timeout)
        except (AssertionError, OSError) as error:
            raise SystemExit(f'FAIL {case.name} via {case.interface}: {error}') from error
    print(f'PASS {args.mode}: 2 DNS queries and {len(CASES)} complete DHCP exchanges', flush=True)


if __name__ == '__main__':
    main()
