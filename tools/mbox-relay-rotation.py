#!/usr/bin/env python3
"""Opt-in, bounded, idle-only FastCGI recycle, driven from the Origin VPS.

No daemon, passwords or production changes unless enabled and installed by an admin.
One eligible worker per interval; Apache owns subsequent worker creation.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import time

CONFIG = Path('/etc/mbox/relay-rotation.json')
PROFILE = Path('/etc/mbox/relay-deploy.json')
STATE = Path('/var/lib/mbox/relay-rotation/last_success')

REMOTE = r'''
import os, pathlib, signal, stat, subprocess, sys

web = pathlib.Path(sys.argv[1])
dry = sys.argv[2] == 'dry'
if not web.is_absolute() or web.is_symlink() or not web.is_dir():
    raise SystemExit('ROTATION_REFUSED=invalid_webroot')
exe = web / 'relay.fcgi'
if exe.is_symlink() or not exe.is_file() or exe.stat().st_uid != os.geteuid():
    raise SystemExit('ROTATION_REFUSED=invalid_binary')
expected = exe.stat()
# A SIGUSR1 sent to an older relay would terminate it without draining.
# The marker is emitted only by the explicitly rotatable binary.
capability = subprocess.run([str(exe), '--rotation-capability'], capture_output=True,
                            timeout=10, text=True)
check = subprocess.run([str(exe), '--check-config'], capture_output=True,
                       timeout=10, text=True)
if (capability.returncode or capability.stdout.strip() != 'MBOX_FCGI_IDLE_ROTATE_V1'
        or check.returncode or check.stdout.strip() != 'MBOX_RELAY_CONFIG_OK'):
    raise SystemExit('ROTATION_REFUSED=relay_without_idle_retirement_or_invalid_config')
# A pidfd prevents accidental signalling of a reused PID.
if not hasattr(os, 'pidfd_open') or not hasattr(signal, 'pidfd_send_signal'):
    raise SystemExit('ROTATION_REFUSED=pidfd_unavailable')
workers = []
for entry in pathlib.Path('/proc').iterdir():
    if not entry.name.isdecimal():
        continue
    try:
        if entry.stat().st_uid != os.geteuid():
            continue
        current = (entry / 'exe').stat()
        if (current.st_dev, current.st_ino) != (expected.st_dev, expected.st_ino):
            continue
        if os.readlink(entry / 'exe') != str(exe):
            continue
        # Never signal a freshly launched worker before it installs its handler.
        fields = (entry / 'stat').read_text().rsplit(')', 1)[1].split()
        start_ticks = int(fields[19])  # /proc/<pid>/stat field 22
        uptime = float(pathlib.Path('/proc/uptime').read_text().split()[0])
        if uptime - start_ticks / os.sysconf('SC_CLK_TCK') < 60:
            continue
        workers.append(int(entry.name))
    except (OSError, ValueError):
        continue
workers.sort()
if not workers:
    print('ROTATION_RESULT=no_eligible_worker')
    raise SystemExit(0)
pid = workers[0]
if dry:
    print('ROTATION_RESULT=dry_run workers=%d' % len(workers))
    raise SystemExit(0)
try:
    fd = os.pidfd_open(pid, 0)
    try:
        # Validate the live executable again after obtaining the pidfd.
        current = os.stat('/proc/%d/exe' % pid)
        if (current.st_dev, current.st_ino) != (expected.st_dev, expected.st_ino):
            raise SystemExit('ROTATION_REFUSED=worker_changed')
        signal.pidfd_send_signal(fd, signal.SIGUSR1)
    finally:
        os.close(fd)
except (OSError, ProcessLookupError) as exc:
    raise SystemExit('ROTATION_REFUSED=process_changed_or_unavailable') from exc
print('ROTATION_RESULT=signal_sent count=1 other_workers=%d' % (len(workers)-1))
'''


def owned_file(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('unsafe file: '+str(path))
    st = path.stat()
    if st.st_uid != 0 or st.st_mode & 0o022:
        raise ValueError('file owner/mode unsafe: '+str(path))


def settings():
    if not CONFIG.exists():
        return False, 3
    owned_file(CONFIG)
    val = json.loads(CONFIG.read_text())
    if not isinstance(val, dict) or set(val) != {'enabled', 'interval_hours'}:
        raise ValueError('config must contain enabled and interval_hours only')
    enabled, hours = val['enabled'], val['interval_hours']
    if type(enabled) is not bool or type(hours) is not int or not 1 <= hours <= 168:
        raise ValueError('enabled must be boolean; interval_hours 1..168 integer')
    return enabled, hours


def profile():
    owned_file(PROFILE)
    val = json.loads(PROFILE.read_text())
    if not isinstance(val, dict):
        raise ValueError('invalid relay deployment profile')
    host, web = val.get('ssh'), val.get('remote_dir')
    if not isinstance(host, str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9._-]*@[A-Za-z0-9][A-Za-z0-9.-]*', host):
        raise ValueError('invalid SSH host in relay deployment profile')
    if not isinstance(web, str) or not web.startswith('/') or '\n' in web:
        raise ValueError('invalid remote_dir in relay deployment profile')
    return host, web


def remote_run(dry):
    host, web = profile()
    # The bootstrap is quoted into a remote shell command; source travels on
    # stdin and never includes keys, URLs or profile secrets.
    bootstrap = 'import sys; n=int(sys.stdin.buffer.readline()); b=sys.stdin.buffer.read(n); assert len(b)==n; exec(compile(b,"<relay-rotation>","exec"))'
    cmd = 'python3 -c '+shlex.quote(bootstrap)+' '+shlex.quote(web)+' '+('dry' if dry else 'run')
    payload = REMOTE.encode()
    args = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'ConnectTimeout=8', '-o', 'ServerAliveInterval=5',
            '-o', 'ServerAliveCountMax=2', host, cmd]
    proc = subprocess.run(args, input=str(len(payload)).encode()+b'\n'+payload,
                          capture_output=True, timeout=35)
    result = proc.stdout.decode(errors='replace').strip()
    if proc.returncode or not result.startswith('ROTATION_RESULT='):
        error = proc.stderr.decode(errors='replace').strip().splitlines()
        raise RuntimeError('SSH rotation failed: '+(error[-1][:160] if error else 'unverified response'))
    print(result)
    return result


def run():
    ap=argparse.ArgumentParser(description=__doc__)
    op=ap.add_mutually_exclusive_group(required=True)
    op.add_argument('--status', action='store_true', help='read-only state; no SSH')
    op.add_argument('--dry-run', action='store_true', help='SSH preflight without signals')
    op.add_argument('--once', action='store_true', help='timer entry point, obeys config and interval')
    a=ap.parse_args()
    if os.geteuid()!=0:
        raise ValueError('run on Origin as root')
    enabled,hours=settings()
    if a.status:
        print('RELAY_ROTATION_ENABLED='+str(enabled).lower())
        print('RELAY_ROTATION_INTERVAL_HOURS='+str(hours))
        print('RELAY_ROTATION_STATE='+('present' if STATE.exists() else 'never'))
        return
    if a.dry_run:
        print('RELAY_ROTATION_DRY_RUN (no signals)')
        remote_run(True)
        return
    if not enabled:
        print('RELAY_ROTATION_DISABLED')
        return
    STATE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if STATE.parent.is_symlink() or STATE.parent.stat().st_uid!=0 or STATE.parent.stat().st_mode & 0o077:
        raise ValueError('unsafe state directory')
    fd=os.open(STATE, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'r+', encoding='utf-8') as f:
        if os.fstat(f.fileno()).st_uid!=0 or os.fstat(f.fileno()).st_mode & 0o077:
            raise ValueError('unsafe state file')
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        old=f.read().strip()
        last=float(old) if old else 0.0
        now=time.time()
        if last > now+300:
            raise ValueError('future timestamp in rotation state')
        if now-last < hours*3600:
            print('RELAY_ROTATION_NOT_DUE')
            return
        result=remote_run(False)
        if result.startswith('ROTATION_RESULT=signal_sent '):
            f.seek(0)
            f.write(str(int(time.time()))+'\n')
            f.truncate()
            f.flush()
            os.fsync(f.fileno())

if __name__=='__main__':
    try:
        run()
    except (OSError, ValueError, json.JSONDecodeError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print('ROTATION_FAILED='+type(exc).__name__+': '+str(exc), file=sys.stderr)
        raise SystemExit(1)
