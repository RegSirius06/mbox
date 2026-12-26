"""Static site publisher. Also runs unprivileged on the relay over SSH stdin."""
import base64
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import zipfile

THEMES = ('nebosvod', 'pulse', 'duet', 'pigment', 'takt')
ARCHIVE = 'f5804df737253b719ee8ef26ba2f1f51d2eab5d7a9804283d476d5df5132b829'
LEGACY = {
    '404.html': '1402662552a6c112c9b092633bdf4dec03d595987ee304b1f78491c08ebe3291',
    'index.html': '2067af1c5ce3fb6a105180648cc397ebcef105efa50e16e99954bec8d682fd49',
}
ROOT = Path('/srv/mbox-site')
PRIVATE = Path('/var/lib/mbox-sites')
STATE = 'mbox-site.json'
BACKUP = 'mbox-site-previous.json'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_name(name):
    if not re.fullmatch(r'(?:(?:assets|sky|css|js|img|images|fonts)/)?[A-Za-z0-9_-][A-Za-z0-9_.-]{0,95}\.(?:html|css|js|png|jpe?g|gif|webp|svg|ico|woff2?)|robots\.txt|sitemap\.xml', name):
        raise ValueError('invalid static path')
    return name


def import_site(source):
    root = Path(source)
    if not root.is_absolute() or root.resolve()!=root or not root.is_dir() or root==Path('/'):
        raise ValueError('use an absolute static site directory without symlinks')
    # Only import an administrator-controlled build tree. Refuse mixed trees.
    files = {}
    total = 0
    for p in (root,*root.parents):
        if p.stat().st_uid not in (0,os.geteuid()) or p.stat().st_mode & 0o022 and not (p!=root and p.stat().st_uid==0 and p.stat().st_mode & stat.S_ISVTX):
            raise ValueError('use a trusted root-owned path, e.g. /srv/my-site')
    for p in root.rglob('*'):
        st = p.lstat()
        if st.st_uid!=os.geteuid() or st.st_mode & 0o022 or p.is_symlink():
            raise ValueError('unsafe site entry')
        if p.is_dir():
            continue
        name = safe_name(p.relative_to(root).as_posix())
        total += st.st_size
        if not p.is_file() or st.st_nlink!=1 or st.st_size>2000000 or total>16000000 or len(files)>=200:
            raise ValueError('single regular files only, 200 files, 2 MB/file, 16 MB total')
        files[name] = p.read_bytes()
    if not files.get('index.html'):
        raise ValueError('missing index.html')
    files.setdefault('404.html',b'<!doctype html><title>404</title>Not found')
    return files


def render(archive, theme, domain):
    if theme not in THEMES or not re.fullmatch(r'[a-zA-Z0-9.-]{1,253}', domain or ''):
        raise ValueError('invalid site name or hostname')
    raw = archive.read_bytes()
    if digest(raw) != ARCHIVE:
        raise ValueError('five-sites.zip checksum mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as outer:
        inner = outer.read(theme + '.zip')
    with zipfile.ZipFile(io.BytesIO(inner)) as site:
        files = {safe_name(name): site.read(name) for name in site.namelist()}
    for name in ('robots.txt', 'sitemap.xml'):
        files[name] = files[name].replace(b'https://DOMAIN/', b'https://' + domain.encode() + b'/')
    return files


def remove_if_present(path):
    # REG.RU may provide Python 3.6 without Path.unlink(missing_ok=True).
    try:
        path.unlink()
    except FileNotFoundError:
        pass


def write(path, data, mode):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        staged = Path(tmp.name)
        try:
            tmp.write(data)
            tmp.flush()
            os.fchmod(tmp.fileno(), mode)
            os.fsync(tmp.fileno())
            os.replace(staged, path)
        finally:
            remove_if_present(staged)


def state(private):
    p = private / STATE
    if p.is_symlink():
        raise ValueError('unsafe site state')
    return json.loads(p.read_bytes()) if p.exists() else dict(theme=None, files={})


def encode(files):
    return {k: base64.b64encode(v).decode() for k, v in files.items()}


def decode(files):
    return {safe_name(k): base64.b64decode(v, validate=True) for k, v in files.items()}


def apply_tree(web, private, names, files, info, modes):
    for folder in {(web/n).parent for n in files}:
        if not folder.exists():
            folder.mkdir()
            folder.chmod(0o755)
    for name in sorted(files, key=lambda n: n == 'index.html'):
        write(web / name, files[name], modes.get(name, 0o644))
    for name in names - files.keys():
        remove_if_present(web / name)
    write(private / STATE, json.dumps(info).encode(), 0o600)


def publish(web, private, theme, files, apply, rollback=False):
    for p in (web, private):
        if not p.is_absolute() or p.resolve() != p or not p.is_dir() or p == Path('/'):
            raise ValueError('unsafe site directory')
    if web == private or web in private.parents or private in web.parents:
        raise ValueError('site directories overlap')
    if private.stat().st_uid != os.geteuid() or stat.S_IMODE(private.stat().st_mode) != 0o700:
        raise ValueError('private directory must be owner-only mode 0700')
    fd = os.open(private, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        old = state(private)
        backup = private / BACKUP
        if backup.is_symlink():
            raise ValueError('unsafe site backup')
        modes = {}
        if rollback:
            snap = json.loads(backup.read_bytes())
            if old != snap['installed']:
                raise ValueError('site changed since last backup')
            modes = snap['modes']
            if any(mode not in (0o600, 0o644) for mode in modes.values()):
                raise ValueError('unsafe previous mode')
            new, files = snap['previous'], decode(snap['files'])
        else:
            if theme not in THEMES + ("custom",) or not LEGACY.keys() <= files.keys():
                raise ValueError('incomplete website')
            new = dict(theme=theme, files={k: digest(v) for k, v in files.items()})
        names = {safe_name(n) for n in old['files'].keys() | files.keys()}
        previous, old_modes = {}, {}
        for name in sorted(names):
            p = web / name
            if p.parent.is_symlink() or p.is_symlink() or (p.exists() and not p.is_file()):
                raise ValueError('unsafe file ' + name)
            if p.parent.exists() and (p.parent.stat().st_uid!=os.geteuid() or p.parent.stat().st_mode & 0o022):
                raise ValueError('unsafe site subdirectory')
            expected = old['files'].get(name)
            if p.exists():
                old_modes[name] = stat.S_IMODE(p.stat().st_mode)
                if p.stat().st_size > 2000000 or old_modes[name] not in (0o600, 0o644):
                    raise ValueError('unexpected size or mode ' + name)
                previous[name] = p.read_bytes()
                if digest(previous[name]) != (expected or LEGACY.get(name)):
                    raise ValueError('refusing custom file ' + name)
            elif expected:
                raise ValueError('missing managed file ' + name)
        print('SITE=' + str(new['theme'] or 'previous'), 'FILES=' + str(len(files)))
        if not apply:
            print('SITE_PREFLIGHT_OK')
            return
        if new == old and previous == files:
            print('SITE_UNCHANGED')
            return
        snapshot = dict(previous=old, installed=new, files=encode(previous), modes=old_modes)
        earlier = backup.read_bytes() if backup.exists() else None
        if not rollback:
            write(backup, json.dumps(snapshot).encode(), 0o600)
        try:
            apply_tree(web, private, names, files, new, modes)
        except Exception:
            apply_tree(web, private, names, previous, old, old_modes)
            if earlier is None:
                remove_if_present(backup)
            else:
                write(backup, earlier, 0o600)
            raise
        print('SITE_RESTORED' if rollback else 'SITE_INSTALLED')
    finally:
        os.close(fd)


def remote():
    web, private = map(Path, sys.argv[1:3])
    data = json.load(sys.stdin.buffer)
    cfg = web / 'relay.json'
    if cfg.is_symlink() or not cfg.is_file():
        raise ValueError('missing or unsafe relay configuration')
    config = json.loads(cfg.read_bytes())
    if config.get('target') != data['origin'] or config.get('allowed_prefixes') != [data['prefix']]:
        raise ValueError('relay origin or route mismatch')
    publish(web, private, data['theme'], decode(data['files']), data['apply'], data['rollback'])
