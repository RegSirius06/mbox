#!/usr/bin/env python3
"""Install a Caddyfile subscription or static site route conservatively with validation and rollback.

Only changes an exact single-host site block, not global Caddy config. Stdlib.
"""
import argparse
import json
from urllib.parse import urlparse
import configparser
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone

CONF = Path('/etc/mbox/mbox.conf')
ROUTE = '    handle /mbox/sub/* {\n        log_skip\n        reverse_proxy 127.0.0.1:18450\n    }\n'


# Only the five shipped sites. Never put the relay bundle or /etc under a file server.
SITE_ROUTE = """    @public_static path / /404.html /about.html /ac.html /air.css /air.js /app.js /as.html /cb.html /cc.html /ci.html /coast.webp /cs.html /cu.html /guide.html /icon.svg /index.html /key.html /mark.svg /ns.html /robots.txt /sc.html /sitemap.xml /sky/ac.webp /sky/as.webp /sky/cb.webp /sky/cc.webp /sky/ci.webp /sky/cover.webp /sky/cs.webp /sky/cu.webp /sky/ns.webp /sky/sc.webp /sky/st.webp /st.html /style.css
    handle @public_static {
        root * /srv/mbox-site
        file_server
    }
"""


def current_site_route():
    state = Path('/var/lib/mbox-sites/mbox-site.json')
    if not state.exists():
        return SITE_ROUTE
    info = json.loads(state.read_bytes())
    if info['theme']!='custom':
        return SITE_ROUTE
    names = sorted(info['files'])
    if not names or any(not re.fullmatch(r'(?:[a-z]+/)?[A-Za-z0-9_-][A-Za-z0-9_.-]+',n) for n in names):
        raise ValueError('invalid site manifest')
    return '    @public_static path / /'+' /'.join(names)+'\n'+SITE_ROUTE.split('\n',1)[1]


def domain_name(site=False):
    cfg = configparser.ConfigParser(interpolation=None)
    if not cfg.read(CONF):
        raise ValueError('missing /etc/mbox/mbox.conf')
    if site:
        name = urlparse(cfg['server']['origin_url']).hostname
        if not re.fullmatch(r'[A-Za-z0-9.-]{1,253}', name or ''):
            raise ValueError('invalid origin domain')
        return name
    name = cfg.get('quic', 'server_name', fallback='').strip()
    if not name or not re.fullmatch(r'[A-Za-z0-9.-]{1,253}', name):
        raise ValueError('set [quic] server_name in mbox.conf before installing Caddy route')
    return name


def edit_caddy(text, domain, site=False):
    if not site and ('reverse_proxy 127.0.0.1:18450' in text or '/mbox/sub/*' in text):
        raise ValueError('a subscription route already exists; inspect manually')
    lines = text.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines)
              if re.fullmatch(r'\s*(?:https://)?' + re.escape(domain) + r'(?::443)?\s*\{\s*(?:#.*)?\n?', line)]
    if len(starts) != 1:
        raise ValueError('expected exactly one standalone Caddyfile site block for '+domain+'; refusing complex or JSON config')
    start = starts[0]
    # Conservative syntax detection; refuse quoted braces and inline nested site blocks.
    if site:
        route = current_site_route()
        body = ''.join(lines[start+1:])
        if body.startswith('    @public_static path / /') and body.partition('\n')[2].startswith(SITE_ROUTE.partition('\n')[2]):
            rest = body.partition('\n')[2][len(SITE_ROUTE.partition('\n')[2]):]
            return ''.join(lines[:start+1])+route+rest
    if site and SITE_ROUTE in text:
        if ''.join(lines[start+1:]).startswith(SITE_ROUTE):
            return text
        raise ValueError('static route already configured, check target domain and file manually')
    depth = 1
    closed = False
    for line in lines[start+1:]:
        if '"' in line or "'" in line:
            raise ValueError('quoted Caddyfile block: manual integration required')
        stripped = line.split('#', 1)[0]
        if site and re.match(r'\s*(?:root|file_server|import|@public_static|handle_path /|handle /)(?:\s|$)', stripped):
            raise ValueError('existing static or custom route, merge manually')
        depth += stripped.count('{') - stripped.count('}')
        if depth < 0:
            raise ValueError('unbalanced Caddyfile')
        if depth == 0:
            closed = True
            break
    if not closed:
        raise ValueError('unbalanced site block')
    lines.insert(start+1, route if site else ROUTE)
    return ''.join(lines)


def main():
    p = argparse.ArgumentParser()
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', action='store_true')
    group.add_argument('--apply', action='store_true')
    p.add_argument('--file', type=Path, default=Path('/etc/caddy/Caddyfile'))
    p.add_argument('--site', action='store_true')
    a = p.parse_args()
    if a.site and not Path('/srv/mbox-site/index.html').is_file():
        p.error('run mboxctl site set first')
    f = a.file
    if f.is_symlink() or not f.is_file() or f.stat().st_size > 262144:
        p.error('expected real Caddyfile <=256 KiB')
    domain = domain_name(a.site)
    original = f.read_text()
    proposed = edit_caddy(original, domain, a.site)
    if original == proposed:
        print('Site route already present:', domain)
        return 0
    if a.check:
        print('CADDY PREFLIGHT OK:', 'static site' if a.site else '/mbox/sub/*', domain)
        return 0
    if os.geteuid() != 0:
        p.error('apply requires root')
    if not a.site and subprocess.run(['systemctl','is-active','--quiet','mbox-subscription.service']).returncode:
        p.error('subscription service inactive')
    backup = f.parent / (f.name+('.mbox-site.' if a.site else '.mbox-subs.')+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.bak')
    shutil.copy2(f, backup)
    tmp = f.with_name('.'+f.name+'.mbox-subs.tmp')
    try:
        fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'w') as out:
            out.write(proposed)
            out.flush(); os.fsync(out.fileno())
        os.chmod(tmp, f.stat().st_mode & 0o777)
        os.chown(tmp, f.stat().st_uid, f.stat().st_gid)
        os.replace(tmp, f)
        if subprocess.run(['caddy','validate','--config',str(f)]).returncode:
            raise RuntimeError('Caddy validation failed')
        if subprocess.run(['systemctl','reload','caddy.service']).returncode:
            raise RuntimeError('Caddy reload failed')
        print('CADDY SITE: https://'+domain+'/' if a.site else 'CADDY SUBSCRIPTIONS LIVE: https://'+domain+'/mbox/sub/<secret>')
        print('BACKUP:', backup)
        return 0
    except Exception:
        shutil.copy2(backup, f)
        subprocess.run(['systemctl','reload','caddy.service'], check=False)
        raise
    finally:
        tmp.unlink(missing_ok=True)

if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError) as e:
        print('ERROR:', e, file=sys.stderr)
        sys.exit(1)
