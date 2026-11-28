#!/usr/bin/env python3
"""Read-only beta.5 route migration preflight. Never edits configuration or prints secrets."""
import argparse
import configparser
import ipaddress
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

MAX_PROFILES = 12
ID = re.compile(r'[A-Za-z0-9_-]{1,32}\Z')
EXIT_ID = re.compile(r'[a-z][a-z0-9_-]{0,15}\Z')


def read_json(path, kind, errors):
    if path.is_symlink():
        errors.append(kind + ': symlink forbidden')
        return None
    if not path.is_file():
        errors.append(kind + ': absent; explicit configuration required')
        return None
    if path.stat().st_size > 8192:
        errors.append(kind + ': config too large')
        return None
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (ValueError, OSError, UnicodeError):
        errors.append(kind + ': malformed JSON')
        return None


def valid_endpoint(value):
    if not isinstance(value, dict) or set(value) != {'id', 'name', 'url'}:
        return False
    if not isinstance(value['id'], str) or not ID.fullmatch(value['id']):
        return False
    if not isinstance(value['name'], str) or not 1 <= len(value['name']) <= 48:
        return False
    if not isinstance(value['url'], str):
        return False
    try:
        url = urlsplit(value['url'])
        return (url.scheme == 'https' and bool(url.hostname) and not url.username
                and not url.password and not url.query and not url.fragment
                and not url.path.endswith('/')
                and (url.port is None or 1 <= url.port <= 65535))
    except ValueError:
        return False


def valid_exit(value):
    if not isinstance(value, dict) or set(value) != {'id', 'name', 'upstream'}:
        return False
    if not isinstance(value['id'], str) or not EXIT_ID.fullmatch(value['id']):
        return False
    if not isinstance(value['name'], str) or not 1 <= len(value['name']) <= 48:
        return False
    addr = value.get('upstream')
    if not isinstance(addr, str):
        return False
    try:
        if addr.startswith('['):
            h, port = addr[1:].split(']:', 1)
        else:
            h, port = addr.rsplit(':', 1)
        return ipaddress.ip_address(h).is_loopback and port.isdecimal() and 1 <= int(port) <= 65535
    except (ValueError, IndexError):
        return False


def audit(root):
    errors = []
    warnings = []
    conf = root / 'mbox.conf'
    cp = configparser.ConfigParser(interpolation=None)
    try:
        if conf.is_symlink() or not cp.read(conf):
            errors.append('mbox.conf: absent or symlink')
    except (OSError, configparser.Error):
        errors.append('mbox.conf: invalid')
    ingress = read_json(root / 'subscription-endpoints.json', 'ingress', errors)
    egress = read_json(root / 'egress.json', 'egress', errors)
    entries = ingress.get('endpoints') if isinstance(ingress, dict) else None
    exits = egress.get('exits') if isinstance(egress, dict) else None
    if not isinstance(entries, list) or not entries or len(entries) > MAX_PROFILES or not all(map(valid_endpoint, entries)):
        if ingress is not None:
            errors.append('ingress: require 1..12 valid explicit entries')
        entries = []
    if not isinstance(exits, list) or not exits or len(exits) > MAX_PROFILES or not all(map(valid_exit, exits)):
        if egress is not None:
            errors.append('egress: require 1..12 valid explicitly named exits')
        exits = []
    if entries and len({e['id'] for e in entries}) != len(entries):
        errors.append('ingress: duplicate ID')
    if exits and len({e['id'] for e in exits}) != len(exits):
        errors.append('egress: duplicate ID')
    routes = []
    if entries and exits:
        for endpoint in entries:
            for ex in exits:
                rid = endpoint['id'] + '_' + ex['id']
                if not ID.fullmatch(rid):
                    errors.append('route ID exceeds 32 characters: ' + rid[:32])
                routes.append({'id': rid, 'ingress_id': endpoint['id'], 'egress_id': ex['id']})
        if len(routes) > MAX_PROFILES:
            errors.append('route count exceeds 12')
        if len({r['id'] for r in routes}) != len(routes):
            errors.append('route IDs collide')
    if cp.has_option('server', 'upstream'):
        warnings.append('Legacy server.upstream exists; must not become an implicit default after migration')
    if (root/'subscription-default-exit-label').exists():
        warnings.append('Legacy default exit label exists; remove only after backup and migration')
    return {
        'ready_for_route_code_change': not errors,
        'ingress_ids': [e['id'] for e in entries],
        'egress_ids': [e['id'] for e in exits],
        'route_count': len(routes),
        'routes': routes,
        'blockers': errors,
        'warnings': warnings,
        'note': 'READ ONLY. No keys, PSKs, URLs, account IDs or credential values are exported.',
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--etc', type=Path, default=Path('/etc/mbox'))
    args = p.parse_args()
    result = audit(args.etc)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['ready_for_route_code_change'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
