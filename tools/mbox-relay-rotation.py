#!/usr/bin/env python3
"""Scheduled REG.RU maintenance. All writers take the same Origin directory lock."""
import configparser
import contextlib
import datetime
import hashlib
import http.client
import tempfile
from urllib.parse import urlsplit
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

PREAMBLE = r'''
import os, pathlib, signal, stat, subprocess, sys, select, time

web = pathlib.Path(sys.argv[1])
dry = sys.argv[2] == 'dry'
if web.resolve() != web or not web.is_absolute() or web.is_symlink() or not web.is_dir():
    raise SystemExit('ROTATION_REFUSED=invalid_webroot')
exe = web / 'relay.fcgi'
if exe.is_symlink() or not exe.is_file() or exe.stat().st_uid != os.geteuid():
    raise SystemExit('ROTATION_REFUSED=invalid_binary')
expected = exe.stat()
if expected.st_nlink != 1 or expected.st_mode & 0o022:
    raise SystemExit('ROTATION_REFUSED=unsafe_binary')
# An open /proc/PID directory is a stable signal target on older enterprise
# kernels that support pidfd_send_signal but lack pidfd_open. Probe signal 0
# on ourselves first. Never send a signal by numeric PID.
if not hasattr(signal, 'pidfd_send_signal'):
    raise SystemExit('ROTATION_REFUSED=pidfd_unavailable')
native = hasattr(os, 'pidfd_open')
def pin(pid):
    if native:
        return os.pidfd_open(pid, 0)
    return os.open('/proc/%d' % pid, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)

try:
    probe = pin(os.getpid())
    try:
        signal.pidfd_send_signal(probe, 0)
    finally:
        os.close(probe)
except OSError:
    raise SystemExit('ROTATION_REFUSED=pidfd_unavailable')

# A SIGUSR1 sent to an older relay would terminate it without draining.
def check_relay(option, marker):
    result = subprocess.run([str(exe), option], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=10)
    if result.returncode or result.stdout.strip() != marker:
        raise SystemExit('ROTATION_REFUSED=relay_without_idle_retirement_or_invalid_config')
check_relay('--rotation-capability', b'MBOX_FCGI_IDLE_ROTATE_V1')
check_relay('--check-config', b'MBOX_RELAY_CONFIG_OK')

def exited(fd):
    # A /proc directory fd cannot be polled. Read through the pinned directory
    # so a recycled PID cannot be mistaken for the original process.
    try:
        status = os.open('stat', os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
        with os.fdopen(status, 'rb') as f:
            state = f.read(4096).rsplit(b') ', 1)[-1].split()[0]
        return state in (b'Z', b'X', b'x')
    except (FileNotFoundError, ProcessLookupError):
        return True

def matches(entry):
    current = (entry / 'exe').stat()
    return (entry.stat().st_uid == current.st_uid == expected.st_uid
            and (current.st_dev, current.st_ino) == (expected.st_dev, expected.st_ino)
            and os.readlink(entry / 'exe') == str(exe) and exe.samefile(entry / 'exe'))

workers = []
for entry in pathlib.Path('/proc').iterdir():
    if not entry.name.isdecimal():
        continue
    try:
        if entry.stat().st_uid != os.geteuid():
            continue
        link = os.readlink(entry / 'exe')
        if link == str(exe) + ' (deleted)':
            raise SystemExit('ROTATION_REFUSED=stale_instance')
        if link != str(exe):
            continue
        current = (entry / 'exe').stat()
        if (current.st_dev, current.st_ino) != (expected.st_dev, expected.st_ino):
            raise SystemExit('ROTATION_REFUSED=worker_changed')
        # Never signal a freshly launched worker before it installs its handler.
        fields = (entry / 'stat').read_text().rsplit(')', 1)[1].split()
        start_ticks = int(fields[19])  # /proc/<pid>/stat field 22
        uptime = float(pathlib.Path('/proc/uptime').read_text().split()[0])
        if sys.argv[3] == 'idle' and uptime - start_ticks / os.sysconf('SC_CLK_TCK') < 60:
            continue
        workers.append(int(entry.name))
    except (OSError, ValueError):
        continue
workers.sort()
'''
REMOTE = PREAMBLE + r'''
if dry:
    print('ROTATION_RESULT=dry_run workers=%d' % len(workers))
    raise SystemExit(0)
if not workers:
    print('ROTATION_RESULT=no_eligible_worker')
    raise SystemExit(0)
pid = workers[0]
try:
    fd = pin(pid)
    try:
        # Validate the live executable again after obtaining the pidfd.
        current = os.stat('/proc/%d/exe' % pid)
        if not matches(pathlib.Path('/proc') / str(pid)):
            raise SystemExit('ROTATION_REFUSED=worker_changed')
        signal.pidfd_send_signal(fd, signal.SIGUSR1)
    finally:
        os.close(fd)
except (OSError, ProcessLookupError) as exc:
    raise SystemExit('ROTATION_REFUSED=process_changed_or_unavailable') from exc
print('ROTATION_RESULT=signal_sent count=1 other_workers=%d' % (len(workers)-1))
'''


FULL = PREAMBLE + r'''
# Pin and verify the whole snapshot before sending the first termination.
pinned = []
poll = select.poll()
for pid in workers:
    fd = pin(pid)
    entry = pathlib.Path('/proc') / str(pid)
    if not matches(entry):
        raise SystemExit('ROTATION_REFUSED=worker_changed')
    signal.pidfd_send_signal(fd, 0)
    pinned.append((fd, entry))
    if native:
        poll.register(fd, select.POLLIN)
if dry:
    print('ROTATION_RESULT=dry_run workers=%d' % len(pinned))
    raise SystemExit(0)
for fd, entry in pinned:
    if not matches(entry):
        raise SystemExit('ROTATION_REFUSED=worker_changed')
    signal.pidfd_send_signal(fd, signal.SIGTERM)
pending = {fd for fd, _ in pinned}
deadline = time.monotonic() + 8
while pending and time.monotonic() < deadline:
    if not native:
        pending = {fd for fd in pending if not exited(fd)}
        if pending:
            time.sleep(0.1)
        continue
    for fd, flags in poll.poll(200):
        if flags & select.POLLIN:
            poll.unregister(fd)
            pending.discard(fd)
if pending:
    raise SystemExit('ROTATION_REFUSED=worker_exit_timeout')
print('ROTATION_RESULT=restarted count=%d' % len(pinned))
'''

def owned_file(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('unsafe file: '+str(path))
    st = path.stat()
    if st.st_uid != 0 or st.st_mode & 0o022:
        raise ValueError('file owner/mode unsafe: '+str(path))


def configuration():
    if not CONFIG.exists():
        # A first explicit enable uses a daily full cycle. Preserve RC2 idle files.
        return False, 24, 'full'
    owned_file(CONFIG)
    val = json.loads(CONFIG.read_text())
    if not isinstance(val, dict) or set(val) - {'enabled', 'interval_hours', 'mode'}:
        raise ValueError('invalid configuration')
    enabled, hours, mode = val.get('enabled'), val.get('interval_hours'), val.get('mode', 'idle')
    if type(enabled) is not bool or type(hours) is not int or not 1 <= hours <= 168 or mode not in ('idle','full'):
        raise ValueError('invalid settings')
    return enabled, hours, mode


def settings():
    return configuration()[:2]


def profile():
    owned_file(PROFILE)
    val = json.loads(PROFILE.read_text())
    if not isinstance(val, dict) or set(val) - {'ssh', 'remote_dir', 'remote_private_dir'}:
        raise ValueError('invalid profile')
    host, web = val.get('ssh'), val.get('remote_dir')
    if not isinstance(host, str) or not re.fullmatch(r'(?:[A-Za-z0-9_][A-Za-z0-9._-]*@)?[A-Za-z0-9][A-Za-z0-9._-]*', host):
        raise ValueError('invalid SSH target')
    if not isinstance(web, str) or web == '/' or not web.startswith('/') or os.path.normpath(web) != web or '\n' in web:
        raise ValueError('invalid directory')
    return host, web


class RotationError(RuntimeError):
    """Fixed diagnostic codes only, never remote stderr."""


def key_path():
    return Path('/root/.ssh') / ('mbox-rotation-'+target()[:16])


def remote_error(proc):
    detail = proc.stderr.decode(errors='replace')[:4096]
    for key in ('invalid_webroot','invalid_binary','unsafe_binary',
                'relay_without_idle_retirement_or_invalid_config','pidfd_unavailable',
                'stale_instance','worker_changed','process_changed_or_unavailable',
                'worker_exit_timeout','unexpected_command'):
        if 'ROTATION_REFUSED='+key in detail:
            return key
    if proc.returncode==255:
        if 'Host key verification failed' in detail or 'HOST IDENTIFICATION HAS CHANGED' in detail:
            return 'host_key'
        if 'Permission denied' in detail:
            return 'ssh_publickey'
        return 'ssh_unavailable'
    if 'PermissionError' in detail:
        return 'worker_permission'
    if 'python3' in detail and 'not found' in detail:
        return 'python_missing'
    if 'unexpected keyword argument' in detail and ('capture_output' in detail or "'text'" in detail):
        return 'remote_python_old'
    if "can't open file" in detail:
        return 'remote_helper_missing'
    if 'TimeoutExpired' in detail:
        return 'relay_check_timeout'
    if 'ProcessLookupError' in detail or ('FileNotFoundError' in detail and '/proc/' in detail):
        return 'worker_changed'
    if 'OSError: [Errno 38]' in detail:
        return 'remote_syscall_unavailable'
    if 'Traceback (most recent call last)' in detail:
        return 'remote_python_exception'
    if proc.returncode:
        return 'remote_exit_'+str(abs(proc.returncode))
    if not proc.stdout.strip():
        return 'empty_reply'
    if any(line.startswith(b'ROTATION_RESULT=') for line in proc.stdout.splitlines()):
        return 'malformed_result'
    return 'unexpected_reply'


def remote_run(dry, mode='idle'):
    host, web = profile()
    bootstrap = 'import sys; n=int(sys.stdin.buffer.readline()); b=sys.stdin.buffer.read(n); assert len(b)==n; exec(compile(b,"<relay-rotation>","exec"))'
    cmd = 'python3 -c '+shlex.quote(bootstrap)+' '+shlex.quote(web)+' '+('dry' if dry else 'run')+' '+mode
    payload = (FULL if mode == 'full' else REMOTE).encode()
    args = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'PreferredAuthentications=publickey', '-o', 'ConnectTimeout=8',
            '-o', 'ServerAliveInterval=5', '-o', 'ServerAliveCountMax=2', host, cmd]
    key = key_path()
    message = str(len(payload)).encode()+b'\n'+payload
    if key.exists() or key.is_symlink():
        owned_file(key)
        if key.stat().st_mode & 0o077:
            raise RotationError('private_key_mode')
        args[-2:] = ['-o','IdentitiesOnly=yes','-o','IdentityAgent=none','-o','ControlPath=none',
                      '-i',str(key),host,'mbox-rotation '+mode+(' dry' if dry else ' run')]
        message = b''
    try:
        proc = subprocess.run(args, input=message, capture_output=True, timeout=45)
    except subprocess.TimeoutExpired as exc:
        raise RotationError('ssh_timeout') from exc
    result = proc.stdout.decode(errors='replace').strip()
    valid = r'dry_run workers=\d+' if dry else (r'restarted count=\d+' if mode == 'full'
            else r'(?:signal_sent count=1 other_workers=\d+|no_eligible_worker)')
    if proc.returncode or not re.fullmatch('ROTATION_RESULT='+valid, result):
        raise RotationError(remote_error(proc))
    print(result, flush=True)
    return result


def atomic(path, value):
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as out:
        try:
            json.dump(value, out)
            out.write('\n')
            out.flush()
            os.fsync(out.fileno())
            os.replace(out.name, path)
            fd = os.open(path.parent, os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            Path(out.name).unlink(missing_ok=True)


def state_dir():
    STATE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if STATE.parent.is_symlink() or STATE.parent.stat().st_uid != 0 or STATE.parent.stat().st_mode & 0o077:
        raise ValueError('unsafe state directory')
    return STATE.parent / 'schedule.json'


def target():
    return hashlib.sha256(json.dumps(profile()).encode()).hexdigest()


def read_state():
    if not STATE.parent.exists():
        return {}
    path = state_dir()
    if not path.exists():
        return {}
    owned_file(path)
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise ValueError('invalid state')
    return data


def origin_anchor():
    stamp = state_dir().with_name('origin-updated')
    if stamp.exists():
        owned_file(stamp)
        return int(stamp.read_text().strip())
    return 0


def deployed(host, web, private):
    # Caller holds the same flock over upload, health verification and rollback.
    if not PROFILE.exists() or (host, web) != profile():
        return
    if json.loads(PROFILE.read_text()).get('remote_private_dir') != private:
        return
    now = int(time.time())
    data = read_state()
    if data.get('target') != target():
        data = {}
    data.pop('retry_after', None)
    anchor = origin_anchor()
    if not anchor or anchor != data.get('anchor'):
        data.update(anchor=anchor or now, cycle=0)
    data.update(target=target(), deploy=now, error='', health='HTTP_200')
    atomic(state_dir(), data)
    atomic(STATE, now)


def health_url():
    cp = configparser.ConfigParser(interpolation=None)
    cp.read(CONFIG.with_name('mbox.conf'))
    url = urlsplit(cp.get('server', 'public_url').rstrip('/') + '/health')
    if url.scheme != 'https' or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError('invalid public URL')
    return url


def healthy():
    url = health_url()
    for attempt in range(3):
        if attempt:
            time.sleep(3)
        conn = http.client.HTTPSConnection(url.hostname, url.port, timeout=7)
        try:
            conn.request('GET', url.path)
            if conn.getresponse().status == 200:
                return True
        except (OSError, http.client.HTTPException):
            pass
        finally:
            conn.close()
    return False


def full_cycle(data, hours, manual=False):
    now = int(time.time())
    anchor = data.get('anchor', 0)
    if not anchor or anchor > now+300 or data.get('target') != target():
        raise ValueError('missing or stale schedule')
    period = hours * 3600
    due = (now - anchor) // period
    if not manual and due <= data.get('cycle', 0):
        print('RELAY_ROTATION_NOT_DUE')
        return
    health_url()
    # Retry only a read-only preflight on later timer ticks if SSH is down.
    if not manual:
        if now < data.get('retry_after', 0) <= now + 120:
            return
        try:
            remote_run(True, 'full')
        except (RuntimeError, OSError, subprocess.SubprocessError):
            data.update(error='ssh_preflight_failed', retry_after=now+120)
            atomic(state_dir(), data)
            raise
    data.pop('retry_after', None)
    # Claim first. A lost SSH reply cannot safely be retried as a second kill.
    if due > data.get('cycle', 0):
        data['cycle'] = due
    data.update(attempt=now, error='unconfirmed', health='unknown', workers=None)
    atomic(state_dir(), data)
    for attempt in range(2):
        try:
            result = remote_run(False, 'full')
        except (RuntimeError, OSError, subprocess.SubprocessError):
            data.update(error='ssh_or_worker_unconfirmed')
            atomic(state_dir(), data)
            raise
        data.update(restart=int(time.time()), workers=int(result.split('count=')[1]))
        if healthy():
            data.update(health='HTTP_200', error='')
            atomic(state_dir(), data)
            print('RELAY_HEALTH=HTTP_200')
            return
        data.update(health='failed', error='health_failed')
        atomic(state_dir(), data)
        if not attempt:
            time.sleep(5)
    raise RuntimeError('health_failed')


def idle_cycle(hours):
    state_dir()
    fd = os.open(STATE, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'r+') as f:
        if os.fstat(fd).st_uid != 0 or os.fstat(fd).st_mode & 0o077:
            raise ValueError('unsafe state')
        last = float(f.read().strip() or 0)
        if last > time.time()+300:
            raise ValueError('clock')
        if time.time()-last < hours*3600:
            print('RELAY_ROTATION_NOT_DUE')
            return
        if remote_run(False).startswith('ROTATION_RESULT=signal_sent '):
            atomic(STATE, int(time.time()))


@contextlib.contextmanager
def exclusive():
    fd = os.open(CONFIG.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


TIMER = 'mbox-relay-rotation.timer'


def status(enabled, hours, mode, data):
    def utc(t):
        return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).isoformat() if t else '-'
    next_at = 0
    if enabled and mode == 'full' and data.get('anchor'):
        next_at = data['anchor'] + (data.get('cycle', 0)+1)*hours*3600
    if enabled and mode == 'idle' and STATE.is_file():
        next_at = int(float(STATE.read_text().strip() or 0)) + hours*3600
    for name, value in dict(enabled=str(enabled).lower(), mode=mode, interval_hours=hours,
            anchor=utc(data.get('anchor')), deploy=utc(data.get('deploy')), restart=utc(data.get('restart')), next=utc(next_at),
            workers=data.get('workers'), health=data.get('health','-'), error=data.get('error') or '-',
            state='present' if STATE.exists() else 'never').items():
        print('RELAY_ROTATION_'+name.upper()+'='+str(value))


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    op = ap.add_mutually_exclusive_group(required=True)
    for name in ('status','dry-run','once','restart','enable','disable','uninstall','origin-updated'):
        op.add_argument('--'+name, action='store_true')
    ap.add_argument('--mode', choices=['idle','full'])
    ap.add_argument('--hours', type=int, choices=range(1,169), metavar='1..168')
    a = ap.parse_args(argv)
    if os.geteuid() != 0:
        raise ValueError('root required')
    with exclusive():
        enabled, hours, mode = configuration()
        if a.once:
            if not enabled:
                print('RELAY_ROTATION_DISABLED')
                return
            return full_cycle(read_state(), hours) if mode == 'full' else idle_cycle(hours)
        if a.dry_run:
            return remote_run(True, a.mode or mode)
        if a.disable or a.uninstall:
            atomic(CONFIG, dict(enabled=False, interval_hours=hours, mode=mode))
            subprocess.run(['systemctl','disable','--now',TIMER], check=True)
            if a.uninstall:
                for unit in (TIMER, 'mbox-relay-rotation.service'):
                    (Path('/etc/systemd/system') / unit).unlink(missing_ok=True)
                subprocess.run(['systemctl','daemon-reload'], check=True)
            print('RELAY_ROTATION_DISABLED')
            return
        data = read_state()
        if data and (not PROFILE.exists() or data.get('target') != target()):
            data = {}
        if a.origin_updated:
            stamp = int(time.time())
            atomic(state_dir().with_name('origin-updated'),stamp)
            if not PROFILE.exists():
                print('ROTATION_PENDING_PROFILE')
                return
            data.update(target=target(), anchor=stamp, cycle=0)
            data.pop('retry_after',None)
            atomic(state_dir(),data)
            # Do not silently override an explicit opt-out or a custom schedule.
            if CONFIG.exists():
                return status(enabled,hours,mode,data)
            a.enable = True
        if a.status:
            return status(enabled, hours, mode, data)
        if a.enable:
            chosen = a.mode or mode
            interval = a.hours or (24 if chosen != mode else hours)
            remote_run(True, chosen)
            health_url()
            if chosen == 'full' and not healthy():
                raise RotationError('https_health')
            subprocess.run(['systemctl','enable','--now',TIMER], check=True)
            if not data:
                data = dict(anchor=origin_anchor() or int(time.time()), target=target())
            if interval != hours or chosen != mode:
                last = data.get('attempt', 0)
                data['cycle'] = max(0, (last - data['anchor']) // (interval*3600))
            atomic(state_dir(), data)
            atomic(CONFIG, dict(enabled=True, mode=chosen, interval_hours=interval))
            print('RELAY_ROTATION_ENABLED=true')
            return
        if not data:
            data = dict(anchor=origin_anchor() or int(time.time()), target=target())
        full_cycle(data, hours, manual=True)


if __name__ == '__main__':
    try:
        run()
    except RotationError as exc:
        print('ROTATION_FAILED='+str(exc), file=sys.stderr)
        raise SystemExit(1)
    except Exception as exc:
        print('ROTATION_FAILED='+type(exc).__name__, file=sys.stderr)
        raise SystemExit(1)
