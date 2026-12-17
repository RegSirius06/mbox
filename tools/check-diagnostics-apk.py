#!/usr/bin/env python3
import sys
from zipfile import ZipFile

if len(sys.argv) != 3 or sys.argv[2] not in ('true', 'false'):
    sys.exit('usage: check-diagnostics-apk.py APK true|false')
with ZipFile(sys.argv[1]) as apk:
    dex = [apk.read(n) for n in apk.namelist() if n.startswith('classes') and n.endswith('.dex')]
if not dex:
    sys.exit('FAIL: APK has no DEX')
for forbidden in (b'MBox-update-test-list', b'Test update on next launch', b'DiagnosticsPage;', b'UdpLabProbe;',
                  b'UDP routing (developer)', b'UDP Lab: STUN', b'Transport laboratory'):
    if any(forbidden in code for code in dex):
        sys.exit(f'FAIL: removed debug action {forbidden!r}')
markers = (b'Channel importance=', b'Last probe RTT=', b'VPN notification posted=')
expected = sys.argv[2] == 'true'
for marker in markers:
    if any(marker in code for code in dex) != expected:
        sys.exit(f'FAIL: diagnostic marker {marker!r} does not match {sys.argv[2]}')
for marker in (b'MBox-events-', b'Save a local event journal for support', b'Event log exported', b'EVENT JOURNAL', b'mbox-traffic-stats-'):
    if not any(marker in code for code in dex):
        sys.exit(f'FAIL: missing shared event export marker {marker!r}')
print(f'PASS: APK diagnostic implementation markers match {sys.argv[2]}; shared event export present')
