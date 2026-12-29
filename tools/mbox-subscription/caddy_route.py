#!/usr/bin/env python3
"""Install a Caddyfile subscription or static site route conservatively with validation and rollback.

Only changes an exact single-host site block, not global Caddy config. Stdlib.
"""
import argparse
import fnmatch
import tempfile
import json
from urllib.parse import urlparse
import configparser
import os
from pathlib import Path
import re
import shutil
import stat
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
        if TAG in text:
            raise ValueError('shared route installed, use mboxctl site caddy --shared')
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


CFG = Path('/etc/caddy/Caddyfile')
ROOT = Path('/srv/mbox-site')
TAG = 'mbox_rc3_origin_files'


def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def run(args, limit=30):
    r = subprocess.run(args, capture_output=True, timeout=limit, cwd=CFG.parent)
    need(r.returncode == 0, 'failed: ' + ' '.join(args[:2]))
    return r.stdout


def normalize_handler(obj):
    # Caddy can emit the same hidden files in a different order on each run.
    # Only this list is unordered. Keep route order and every entry intact.
    if obj.get('handler') == 'file_server' and isinstance(obj.get('hide'), list):
        obj['hide'].sort()
    return obj


def adapt_files(*texts, validate=False):
    # Caddy 2.6 treats "-" as a filename. Use the same path for both inputs
    # because Caddy includes it in file_server.hide. Preserve relative imports.
    docs = []
    with tempfile.NamedTemporaryFile(dir=CFG.parent, prefix='.mbox-plan-') as f:
        args = ['caddy', 'adapt', '--adapter', 'caddyfile', '--config', f.name]
        if validate:
            args.append('--validate')
        for text in texts:
            f.seek(0)
            f.truncate()
            f.write(text)
            f.flush()
            result = run(args)
            if not validate:
                docs.append(json.loads(result, object_hook=normalize_handler))
    return docs


def routes(doc, host):
    matches = []
    for server in doc['apps']['http']['servers'].values():
        ports = {addr.rsplit(':',1)[-1] for addr in server.get('listen',[])}
        if '443' not in ports:
            continue
        for r in server.get('routes',[]):
            if any(host in m.get('host',[]) for m in r.get('match',[])):
                need(ports == {'443'} and r.get('match') == [{'host':[host]}]
                     and r.get('terminal') and len(r['handle']) == 1, 'Shared listener or host')
                need(r['handle'][0].get('handler') == 'subroute', 'Unexpected host handler')
                matches.append(r['handle'][0]['routes'])
    need(len(matches) == 1, 'Expected one HTTPS host')
    return matches[0]


def check_delta(before, after, host, paths):
    old, new = adapt_files(before, after)
    orig = routes(old, host)
    modified = routes(new, host)
    need(orig and not orig[-1].get('match') and orig[-1]['handle'][-1]['handler']=='file_server',
         'Expected existing file server fallback')
    for route in orig:
        if not route.get('match'):
            allowed = {'vars', 'headers', 'encode'}
            if route is orig[-1]:
                allowed.add('file_server')
            need(all(h['handler'] in allowed for h in route['handle']), 'Unexpected catch-all')
        for matcher in route.get('match',[]):
            need(set(matcher)=={'path'}, 'Unexpected route matcher')
            for path in matcher['path']:
                need(not any(fnmatch.fnmatchcase(p.lower(),path.lower()) for p in paths),
                     'Overlap with an existing route')
    need(len(modified) == len(orig)+1, 'Unexpected route count')
    extra = modified.pop(-2)
    need(len(extra['handle'])==1 and extra['handle'][0].get('root')==str(ROOT)
         and extra['handle'][0]['handler']=='file_server'
         and len(extra['match'])==1 and extra['match'][0]['path']==paths
         and extra['match'][0]['method']==['GET','HEAD']
         and extra['match'][0]['file']['root']==str(ROOT)
         and extra['match'][0]['not']==[{'header':{'Upgrade':['*']}}],
         'Unexpected static handler or ordering')
    need(old == new, 'Unexpected changes outside the new static handler')
    print('ROUTE_DIFF_OK one file_server on 443, existing handlers preserved')


# Keep the deployed RC3 block byte-identical. Only this specific block can be undone.
def block(paths):
    return (f'''    # BEGIN {TAG}
    @{TAG} {{
        method GET HEAD
        path {' '.join(paths)}
        not header Upgrade *
        file {{
            root {ROOT}
            try_files {{path}} {{path}}index.html
        }}
    }}
    file_server @{TAG} {{
        root {ROOT}
    }}
    # END {TAG}
''').encode()


def shared_plan(src, host, paths, undo):
    rx = rb'(?m)^[ \t]*(?:https://)?'+re.escape(host.encode())+rb'(?::443)?[ \t]*\{[ \t]*(?:#[^\r\n]*)?\r?\n'
    hits = list(re.finditer(rx, src))
    need(len(hits)==1, 'Ambiguous Origin block')
    pos = hits[0].end()
    addition = block(paths)
    if src[pos:].startswith(addition):
        base = src[:pos]+src[pos+len(addition):]
        check_delta(base,src,host,paths)
        return base if undo else src
    need(not undo and TAG.encode() not in src and str(ROOT).encode() not in src,
         'Missing or edited site block, check manually')
    dst = src[:pos]+addition+src[pos:]
    check_delta(src,dst,host,paths)
    return dst


def replace_config(expected, data):
    with tempfile.NamedTemporaryFile(dir=CFG.parent, prefix='.mbox-',delete=False) as f:
        tmp = Path(f.name)
        try:
            st = CFG.stat()
            os.fchown(f.fileno(),st.st_uid,st.st_gid)
            os.fchmod(f.fileno(),stat.S_IMODE(st.st_mode))
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            need(not CFG.is_symlink() and CFG.read_bytes()==expected, 'Concurrent edit, stopped')
            os.replace(tmp,CFG)
        finally:
            tmp.unlink(missing_ok=True)


def reload_caddy():
    run(['caddy','validate','--config',str(CFG),'--adapter','caddyfile'])
    run(['systemctl','reload','caddy.service'],limit=60)
    run(['systemctl','is-active','--quiet','caddy.service'])


def shared_site(site, apply, undo, verify):
    """Called under the existing mboxctl maintenance lock. Never re-enter the CLI."""
    need(not (apply and undo), 'Conflicting route actions')
    need(CFG.is_file() and CFG.resolve() == CFG and CFG.stat().st_uid == 0
         and not CFG.stat().st_mode & 0o022 and CFG.stat().st_size <= 262144, 'Unsafe Caddyfile')
    host = domain_name(True)
    paths = SITE_ROUTE.splitlines()[0].split()[2:]
    if not undo:
        need(ROOT.is_dir() and ROOT.resolve() == ROOT and ROOT.stat().st_uid == 0
             and not ROOT.stat().st_mode & 0o022, 'Unsafe site root')
        state = site.state(site.PRIVATE)
        theme = state['theme']
        need(theme in site.THEMES, 'Select a bundled site first')
        expected = site.render(site.archive, theme, host)
        need({n:site.digest(b) for n,b in expected.items()} == state['files'], 'Unexpected site manifest')
        for path in paths:
            name = path[1:]
            f = ROOT / name
            need(f.resolve() == f, 'Symlink in site tree')
            if f.parent != ROOT and name and f.parent.exists():
                need(f.parent.stat().st_uid == 0 and not f.parent.stat().st_mode & 0o022,
                     'Unsafe site subdirectory')
            if name in expected:
                need(f.is_file() and f.stat().st_uid == 0 and not f.stat().st_mode & 0o022
                     and f.stat().st_size == len(expected[name])
                     and f.read_bytes() == expected[name], 'Site file differs from package')
            elif name:
                need(not f.exists(), 'Unmanaged asset in site directory')
        need(set('/'+n for n in expected) <= set(paths), 'Missing site path')
        print('FILES_OK', theme, len(expected))
    run(['systemctl','is-active','--quiet','caddy.service'])
    src = CFG.read_bytes()
    dst = shared_plan(src, host, paths, undo)
    if src == dst:
        print('ROUTE_ALREADY_INSTALLED')
        if apply:
            verify()
        return
    adapt_files(dst, validate=True)
    if not (apply or undo):
        print('PLAN_OK no changes')
        return
    publish_shared(src, dst, undo, verify)


def publish_shared(src, dst, undo, verify):
    backup = Path(tempfile.mkdtemp(prefix='mbox-site-backup-',dir='/root')) / 'Caddyfile'
    shutil.copy2(CFG, backup)
    print('BACKUP',backup,flush=True)
    replace_config(src,dst)
    try:
        reload_caddy()
        if not undo:
            verify()
    except BaseException:
        replace_config(dst,src)
        reload_caddy()
        print('ROLLBACK_OK',flush=True)
        raise
    print('ROUTE_REMOVED' if undo else 'ORIGIN_SITE_LIVE')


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
