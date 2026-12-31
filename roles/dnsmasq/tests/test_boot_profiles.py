"""Check generic profiles independently of the legacy inventory adapter."""

import unittest

from ansible.errors import AnsibleFilterError

from test_tinkerbell_config import BOOT, MAC, PROFILE, RESERVATION, boot_for, render

GENERIC = {
    'interface': 'provisioning',
    'flags': ['native_pxe'],
    'matches': [{'tag': 'arm64efi', 'option': 'client-arch', 'value': 11}],
    'user_classes': [{'tag': 'ipxe', 'value': 'Tinkerbell'}, {'tag': 'ipxe', 'value': 'iPXE'}],
    'vendor_classes': [{'tag': 'uboot', 'value': 'U-Boot.armv8'}],
    'rules': [
        {'tags': ['native_pxe', 'uboot', '!arm64efi', '!ipxe'],
         'filename': 'pxelinux.0', 'server': PROFILE['tftp_server']},
        {'tags': ['arm64efi', '!ipxe'], 'filename': PROFILE['boot_file'],
         'server': PROFILE['tftp_server']},
        {'tags': ['arm64efi', 'ipxe'], 'filename': PROFILE['script_url']},
    ],
}
SECOND_MAC = '02:00:00:00:00:02'
SECOND_PROFILE = {
    'interface': 'provisioning',
    'matches': [{'tag': 'x64', 'option': 'client-arch', 'value': 9}],
    'rules': [{'tags': ['x64'], 'filename': 'boot-x64.efi'}],
}


class BootProfiles(unittest.TestCase):
    def test_generic_and_legacy_tinkerbell_configs_match(self):
        legacy = dict(RESERVATION, boot_profile='tinkerbell', native_pxe=True, ignore_client_id=True)
        generic = dict(RESERVATION, boot_profile='tinkerbell', boot_tags=['native_pxe'], ignore_client_id=True)
        self.assertEqual(render(legacy, PROFILE), render(generic, profiles={'tinkerbell': GENERIC}))

    def test_multiple_profiles_and_ingress(self):
        enrolled = dict(RESERVATION, boot_profile='tinkerbell', boot_interface='server')
        second = dict(RESERVATION, mac_address=[SECOND_MAC], address='192.0.2.21', boot_profile='other-provider')
        config = render([enrolled, second], profiles={'tinkerbell': GENERIC, 'other-provider': SECOND_PROFILE})
        cases = [
            (MAC, 'server', 11, '', PROFILE['boot_file'] + ',,' + PROFILE['tftp_server']),
            (MAC, 'provisioning', 11, '', BOOT),
            (MAC, 'server', 9, '', BOOT),
            (SECOND_MAC, 'provisioning', 9, '', 'boot-x64.efi'),
            (SECOND_MAC, 'provisioning', 11, 'iPXE', BOOT),
            (SECOND_MAC, 'server', 9, '', BOOT),
        ]
        for mac, interface, architecture, userclass, expected in cases:
            with self.subTest(mac=mac, interface=interface, architecture=architecture):
                self.assertEqual(boot_for(config, mac, interface, architecture, userclass), [expected])

    def test_no_boot_fallback_and_unused_profiles(self):
        self.assertEqual(render(RESERVATION, fallback=''), render(RESERVATION, profiles={'bad': None}, fallback=''))
        self.assertNotIn('dhcp-boot=', render(RESERVATION, fallback=''))
        config = render(dict(RESERVATION, boot_profile='tinkerbell'), profiles={'tinkerbell': GENERIC}, fallback='')
        self.assertEqual(boot_for(config, SECOND_MAC, 'provisioning', 11, ''), [])
        self.assertEqual(boot_for(config, MAC, 'wrong-network', 11, ''), [])
        self.assertEqual(boot_for(config, MAC, 'provisioning', 11, 'iPXE'), [PROFILE['script_url']])
        for disabled in (False, 'false'):
            config = render(dict(RESERVATION, boot_profile='unknown'), dhcp=disabled)
            self.assertNotIn('clammy-dhcp-', config)
            self.assertNotIn('dhcp-host=', config)

    def test_invalid_enrollment_and_rules(self):
        enrolled = dict(RESERVATION, boot_profile='tinkerbell')
        cases = [
            ('unknown boot profile', lambda: render(enrolled)),
            ('conflicts', lambda: render(enrolled, PROFILE, profiles={'tinkerbell': GENERIC})),
            ('boot_interface', lambda: render(dict(enrolled, boot_interface='*'), profiles={'tinkerbell': GENERIC})),
            ('duplicate boot enrollment', lambda: render([enrolled, enrolled], profiles={'tinkerbell': GENERIC})),
            ('is not declared', lambda: render(dict(enrolled, boot_tags=['ipxe']), profiles={'tinkerbell': GENERIC})),
            ('filename', lambda: render(enrolled, profiles={'tinkerbell': dict(GENERIC, rules=[{'filename': 'bad\nline'}])})),
            ('unknown tag', lambda: render(enrolled, profiles={'tinkerbell': dict(GENERIC, rules=[
                {'tags': ['arm64'], 'filename': 'one.efi'}])})),
            ('may overlap', lambda: render(enrolled, profiles={'tinkerbell': dict(GENERIC, rules=[
                {'tags': ['arm64efi'], 'filename': 'one.efi'}, {'tags': ['ipxe'], 'filename': 'two.efi'}])})),
        ]
        for expected, invoke in cases:
            with self.subTest(expected=expected), self.assertRaisesRegex(AnsibleFilterError, expected):
                invoke()


if __name__ == '__main__':
    unittest.main()
