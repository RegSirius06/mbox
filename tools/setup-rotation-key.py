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


def setup():
    if os.geteuid()!=0 or not sys.stdin.isatty():
        raise SystemExit('Use an interactive root terminal on Origin')
    os.umask(0o077)
    with r.exclusive():
        host,web=r.profile()
        if '@' not in host:
            raise SystemExit('A saved user@host profile is required')
        key=r.key_path()
        print('Target',host,'|',web)
        print('Origin private key',key)
        print('Adds one restricted public key and one helper under ~/.ssh on this relay.')
        print('Only checks and idle/full retirement for this webroot are allowed.')
        if input('Confirm the previously verified SSH host. Type KEY: ')!='KEY':
            raise SystemExit('Cancelled')
        key.parent.mkdir(mode=0o700,exist_ok=True)
        if key.parent.resolve()!=key.parent or key.parent.stat().st_uid or key.parent.stat().st_mode & 0o022:
            raise SystemExit('Unsafe root SSH directory')
        if not key.exists() and not key.is_symlink():
            if key.with_suffix('.pub').exists() or key.with_suffix('.pub').is_symlink():
                raise SystemExit('Public key exists without private key')
            subprocess.run(['ssh-keygen','-q','-t','ed25519','-N','','-C',key.name,'-f',str(key)],check=True)
        r.owned_file(key)
        if key.stat().st_mode & 0o077:
            raise SystemExit('Check private key permissions')
        pub=' '.join(subprocess.check_output(['ssh-keygen','-y','-P','','-f',str(key)],text=True).split()[:2])
        if not re.fullmatch('ssh-ed25519 [a-zA-Z0-9+/=]+',pub):
            raise SystemExit('Wrong public key type')
        payload='name=%r\npub=%r\nsource=%r\n'%(key.name+'.py',pub,worker(web))+INSTALL
        subprocess.run(['ssh','-T','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10',
                        '-o','ControlPath=none',host,'python3 -I -'],input=payload,text=True,check=True)
        r.remote_run(True,'full')
        print('ROTATION_KEY_OK')


if __name__=='__main__':
    try:
        setup()
    except r.RotationError as e:
        sys.exit('ROTATION_FAILED='+str(e))
    except (OSError,ValueError,subprocess.CalledProcessError) as e:
        sys.exit('Setup incomplete: '+type(e).__name__)
