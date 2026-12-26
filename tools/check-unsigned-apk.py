#!/usr/bin/env python3
"""CI structural gate; unsigned APK is NEVER a distributable release."""
import sys
from pathlib import Path
from zipfile import ZipFile

if len(sys.argv) != 2:
    sys.exit('usage: check-unsigned-apk.py path/to/app-release-unsigned.apk')
apk = Path(sys.argv[1])
if not apk.is_file():
    sys.exit(f'FAIL: missing unsigned release APK: {apk}')
with ZipFile(apk) as z:
    names = set(z.namelist())
    for name in ('lib/arm64-v8a/libmbox.so', 'lib/arm64-v8a/libmboxquic.so',
                 'lib/arm64-v8a/libhev-socks5-tunnel.so'):
        if name not in names:
            sys.exit(f'FAIL: missing ARM64 native executable {name}')
    if any(x.startswith('lib/') and '/arm64-v8a/' not in x for x in names):
        sys.exit('FAIL: unexpected ABI')
    suspicious = [n for n in names if n.endswith(('mbox-quic-remote.txt', 'mbox-quic-ca.pem'))]
    if suspicious:
        sys.exit('FAIL: QUIC laboratory endpoints/CA bundled: ' + ', '.join(suspicious))
    dex = [z.read(n) for n in names if n.startswith('classes') and n.endswith('.dex')]
if not dex:
    sys.exit('FAIL: APK has no DEX')
for marker in (b'MBox-update-test-list', b'Test update on next launch', b'DiagnosticsPage;',
               b'UdpLabProbe;', b'UpdateTest;', b'UDP routing (developer)', b'UDP Lab: STUN',
               b'Transport laboratory', b'test_downgrade'):
    if any(marker in code for code in dex):
        sys.exit(f'FAIL: removed debug action {marker!r}')
for marker in (b'Channel importance=', b'Notifications allowed=', b'VPN notification posted=',
               b'Last probe RTT=', b'MBox-events-', b'Save a local event journal for support',
               b'Event log exported', b'EVENT JOURNAL', b'mbox-traffic-stats-'):
    if not any(marker in code for code in dex):
        sys.exit(f'FAIL: missing export marker {marker!r}')
print('PASS: native libraries, DEX and export markers checked (signature checked separately)')
