#!/usr/bin/env python3
"""One authenticated loopback-only readiness check for an experimental Origin.

Does not print secrets. Deliberately rejects production configuration paths.
"""
import configparser
import hashlib
import hmac
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


def main():
    if len(sys.argv) != 2:
        raise SystemExit('usage: staging-health.py /opt/mbox-lab')
    root = Path(sys.argv[1]).resolve()
    if not any(str(root).startswith(p) for p in ('/opt/', '/srv/', '/var/lib/')):
        raise SystemExit('refusing unsafe experimental root')
    conf = root / 'etc' / 'mbox.conf'
    if not conf.is_file():
        raise SystemExit('missing experimental config')
    cp = configparser.ConfigParser(interpolation=None)
    if not cp.read(conf):
        raise SystemExit('cannot read experimental config')
    listen = cp['server']['listen']
    if not listen.startswith('127.0.0.1:'):
        raise SystemExit('experimental origin must bind loopback only')
    port = int(listen.rsplit(':', 1)[1])
    path = cp['server']['base_path'] + '/health'
    key_file = Path(cp['server']['origin_hmac_secret']).resolve()
    if root not in key_file.parents:
        raise SystemExit('refusing non-staging HMAC key path')
    secret = bytes.fromhex(key_file.read_text().strip())
    if len(secret) != 32:
        raise SystemExit('invalid HMAC key')
    ts = str(int(time.time()))
    nonce = secrets.token_hex(16)
    msg = '\n'.join(['GET', path, '', ts, nonce, hashlib.sha256(b'').hexdigest()]).encode()
    signature = hmac.new(secret, msg, hashlib.sha256).hexdigest()
    headers = {
        'X-MBox-Origin-Timestamp': ts,
        'X-MBox-Origin-Nonce': nonce,
        'X-MBox-Origin-Signature': signature,
    }
    request = urllib.request.Request(f'http://127.0.0.1:{port}{path}', headers=headers)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=5) as response:
            body = response.read(32)
            if response.status != 200 or body.strip() != b'ready':
                raise SystemExit(f'Experimental origin not ready (HTTP {response.status})')
    except (urllib.error.URLError, TimeoutError) as exc:
        raise SystemExit(f'Experimental origin probe failed: {type(exc).__name__}') from None
    print(f'EXPERIMENTAL_ORIGIN_READY loopback=127.0.0.1:{port}')


if __name__ == '__main__':
    main()
