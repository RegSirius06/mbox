#!/usr/bin/env python3
"""One-time restricted key setup from Origin. Does not deploy or restart the relay."""
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import textwrap

spec = importlib.util.spec_from_file_location('rotation', Path(__file__).with_name('mbox-relay-rotation.py'))
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


def worker(web):
    # This file lives outside the web root. No code or path comes from the SSH client.
    return """import os, sys
request = os.environ.get('SSH_ORIGINAL_COMMAND','')
if request not in ('mbox-rotation idle dry','mbox-rotation full dry',
                   'mbox-rotation idle run','mbox-rotation full run'):
    raise SystemExit('ROTATION_REFUSED=unexpected_command')
# Keep the existing forced command in authorized_keys. EL8 can have Python
# 3.6 as python3 and a system Python 3.12 with pidfd_send_signal alongside.
import signal
alternate = '/usr/bin/python3.12'
if not hasattr(signal, 'pidfd_send_signal') and sys.executable != alternate and os.access(alternate, os.X_OK):
    os.execv(alternate, [alternate, '-I', __file__])
_,mode,action = request.split()
sys.argv = [sys.argv[0], %r, action, mode]
if mode=='full':
%s
else:
%s
""" % (web, textwrap.indent(r.FULL,'    '), textwrap.indent(r.REMOTE,'    '))


INSTALL = r'''
import os, stat, tempfile, fcntl
from pathlib import Path
os.umask(0o077)
d = Path.home()/'.ssh'
d.mkdir(mode=0o700,exist_ok=True)
if not d.is_absolute() or d.resolve()!=d or d.stat().st_uid!=os.getuid() or d.stat().st_mode & 0o022:
    raise SystemExit('unsafe SSH directory')
script=d/name
auth=d/'authorized_keys'
if any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/_.-' for c in str(script)):
    raise SystemExit('unsupported SSH path')
line='restrict,command="python3 -I '+str(script)+'" '+pub+' '+name
for f in (script,auth):
    if f.is_symlink() or (f.exists() and (not f.is_file() or f.stat().st_nlink!=1 or f.stat().st_uid!=os.getuid() or f.stat().st_mode & 0o022)):
        raise SystemExit('unsafe SSH file')
compile(source,'<worker>','exec')
with auth.open('a+b') as out:
    fcntl.flock(out,fcntl.LOCK_EX)
    out.seek(0)
    lines=out.read().splitlines()
    if any(pub.split()[1].encode() in x and x!=line.encode() for x in lines):
        raise SystemExit('existing key has different options')
    with tempfile.NamedTemporaryFile(dir=d,delete=False) as tmp:
        tmp.write(source.encode())
        tmp.flush()
        os.fsync(tmp.fileno())
        os.replace(tmp.name,script)
    if line.encode() not in lines:
        out.write(b'\n'+line.encode()+b'\n')
        out.flush()
        os.fsync(out.fileno())
print('RESTRICTED_KEY_INSTALLED')
'''


def check_worker(ctl, web, private):
    # Only the bundled code is installed. Never execute client-provided Python.
    site = Path(ctl['site_module']().__file__).read_text()
    site += '''
_check_publish = publish
def publish(web, private, theme, files, apply, rollback=False):
    if apply is not False or rollback is not False:
        raise SystemExit('CHECK_REFUSED')
    _check_publish(web, private, theme, files, False, False)
'''
    scripts = {'mbox-check status':ctl['_RELAY_SSH_STATUS'],
               'mbox-check stats':ctl['_RELAY_SSH_STATS'],
               'mbox-check preview':site+'\nremote()\n'}
    for src in scripts.values():
        compile(src, '<check>', 'exec')
    return '''import os,sys
sys.argv = [sys.argv[0], %r, %r]
src = %r.get(os.environ.get('SSH_ORIGINAL_COMMAND',''))
if src is None:
    raise SystemExit('CHECK_REFUSED')
exec(compile(src, '<check>', 'exec'))
''' % (web, private, scripts)


def site_worker(ctl, web, private, server):
    # Pin each complete request, including the rendered domain, files and route.
    import hashlib, json
    from urllib.parse import urlparse
    m = ctl['site_module']()
    domain = urlparse(server['public_url']).hostname
    origin, prefix = server['origin_url'], server['base_path']+'/api/v1/'
    allowed = {}
    for theme in (*m.THEMES, None):
        files = m.render(m.archive, theme, domain) if theme else {}
        packet = dict(origin=origin,prefix=prefix,files=m.encode(files),theme=theme,
                      apply=True,rollback=theme is None)
        wire = json.dumps(packet,sort_keys=True,separators=(',',':')).encode()
        allowed[hashlib.sha256(wire).hexdigest()] = 'mbox-site publish' if theme else 'mbox-site rollback'
    source = Path(m.__file__).read_text()
    source += """
web, private = Path(%r), Path(%r)
os.umask(0o077)
command = os.environ.get('SSH_ORIGINAL_COMMAND','')
if command not in ('mbox-site status','mbox-site publish','mbox-site rollback'):
    raise SystemExit('SITE_COMMAND_REFUSED')
for path in (web,private):
    if (not path.is_absolute() or path.resolve()!=path or not path.is_dir() or path==Path('/')
            or path.stat().st_uid!=os.geteuid() or path.stat().st_mode & 0o022
            or not os.access(str(path),os.R_OK|os.W_OK|os.X_OK)):
        raise SystemExit('SITE_DIR_DENIED')
if (stat.S_IMODE(private.stat().st_mode)!=0o700 or web==private
        or web in private.parents or private in web.parents):
    raise SystemExit('SITE_DIR_DENIED')
cfg = web/'relay.json'
if cfg.is_symlink() or not cfg.is_file():
    raise SystemExit('SITE_TARGET_MISMATCH')
config = json.loads(cfg.read_bytes())
if config.get('target')!=%r or config.get('allowed_prefixes')!=[%r]:
    raise SystemExit('SITE_TARGET_MISMATCH')
if command=='mbox-site status':
    print('MBOX_SITE_ACCESS_OK')
else:
    wire=sys.stdin.buffer.read(2*1024*1024+1)
    if len(wire)>2*1024*1024 or %r.get(digest(wire))!=command:
        raise SystemExit('SITE_PACKET_REFUSED')
    packet=json.loads(wire)
    publish(web,private,packet['theme'],decode(packet['files']),True,command=='mbox-site rollback')
""" % (web, private, origin, prefix, allowed)
    compile(source,'<site-worker>','exec')
    return source


def setup(checks=False,sites=False,control=None,expected=None):
    if os.geteuid()!=0 or not sys.stdin.isatty():
        raise SystemExit('Use an interactive root terminal on Origin')
    os.umask(0o077)
    with r.exclusive():
        if checks or sites:
            import argparse, runpy
            ctl = runpy.run_path('/usr/local/bin/mboxctl')
            host, web, private = ctl['_relay_profile_paths'](argparse.Namespace())
            if sites:
                key = ctl['relay_site_key'](host, web, private)
                source = site_worker(ctl, web, private, ctl['load_conf']()['server'])
            else:
                key = ctl['relay_check_key'](host, web, private)
                source = check_worker(ctl, web, private)
        else:
            host,web=r.profile()
            key=r.key_path()
            source=worker(web)
        if expected and ((host,web)!=expected[:2] or ((checks or sites) and private!=expected[2])):
            raise SystemExit('Профиль изменился. Запустите настройку заново.')
        if '@' not in host:
            raise SystemExit('A saved user@host profile is required')
        print('Target',host,'|',web)
        if checks or sites:
            print('Private directory',private)
        print('Origin private key',key)
        print('Verify the existing check key and activate it on success.' if '--verify' in sys.argv else
              'Adds one restricted public key and one helper under ~/.ssh on this relay.')
        print('Only bundled site publication and rollback. No shell, relay deploy or rotation.' if sites else
              'Read-only relay status, stats and site preview. No deployment or rotation.' if checks
              else 'Only checks and idle/full retirement for this webroot are allowed.')
        if not control and input('Confirm the previously verified SSH host. Type KEY: ')!='KEY':
            raise SystemExit('Cancelled')
        key.parent.mkdir(mode=0o700,exist_ok=True)
        if key.parent.resolve()!=key.parent or key.parent.stat().st_uid or key.parent.stat().st_mode & 0o022:
            raise SystemExit('Unsafe root SSH directory')
        if not key.exists() and not key.is_symlink():
            if (checks or sites) and '--verify' in sys.argv:
                raise SystemExit('Missing check key')
            if key.with_suffix('.pub').exists() or key.with_suffix('.pub').is_symlink():
                raise SystemExit('Public key exists without private key')
            subprocess.run(['ssh-keygen','-q','-t','ed25519','-N','','-C',key.name,'-f',str(key)],check=True)
        r.owned_file(key)
        if key.stat().st_mode & 0o077:
            raise SystemExit('Check private key permissions')
        pub=' '.join(subprocess.check_output(['ssh-keygen','-y','-P','','-f',str(key)],text=True).split()[:2])
        if not re.fullmatch('ssh-ed25519 [a-zA-Z0-9+/=]+',pub):
            raise SystemExit('Wrong public key type')
        payload='name=%r\npub=%r\nsource=%r\n'%(key.name+'.py',pub,source)+INSTALL
        if not (checks or sites) or '--verify' not in sys.argv:
            try:
                channel=['-S',control,'-o','BatchMode=yes'] if control else ['-o','ControlPath=none']
                subprocess.run(['ssh','-T','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10',
                                *channel,host,'python3 -I -'],input=payload,text=True,check=True,timeout=120)
            except subprocess.CalledProcessError:
                if checks and not control:
                    import tempfile
                    with tempfile.NamedTemporaryFile(mode='w', dir='/root', prefix='mbox-check-install-', suffix='.py', delete=False) as out:
                        out.write(payload)
                    print('Offline installer (public key only, no private key). Run on the verified hosting account outside webroot, then use --checks --verify on Origin.')
                    print('INSTALLER='+out.name)
                raise
        if sites:
            status = ctl['site_key_status'](host,key)
            if status != 'OK':
                raise SystemExit('SITE_KEY_TEST_FAILED='+status)
            key.with_suffix('.enabled').touch(mode=0o600)
            print('MBOX_SITE_KEY_OK')
            return
        if checks:
            result = subprocess.run(['ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
                                     '-o','ConnectTimeout=10',*ctl['relay_check_options'](key),
                                     host,'mbox-check status'],capture_output=True,timeout=30,check=True)
            if not re.search(rb'(?m)^REMOTE_SHA256=[a-f0-9]{64}$',result.stdout):
                raise SystemExit('Missing relay status. Key not activated.')
            key.with_suffix('.enabled').touch(mode=0o600)
            print('MBOX_RELAY_CHECK_KEY_OK')
            return
        r.remote_run(True,'full')
        print('ROTATION_KEY_OK')


if __name__=='__main__':
    try:
        if sys.argv[1:] not in ([], ['--checks'], ['--checks','--verify'], ['--sites'], ['--sites','--verify']):
            sys.exit('Usage: setup-rotation-key.py [--checks|--sites [--verify]]')
        setup('--checks' in sys.argv, '--sites' in sys.argv)
    except r.RotationError as e:
        sys.exit('ROTATION_FAILED='+str(e))
    except (OSError,ValueError,subprocess.SubprocessError) as e:
        sys.exit('Setup incomplete: '+type(e).__name__)
