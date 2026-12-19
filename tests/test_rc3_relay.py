"""Exercise the actual scheduler with virtual time, then the remote code in a local fixture."""
import json
import os
import signal
import subprocess
import sys
import time
from types import SimpleNamespace
import pytest
from test_beta5_relay_idle_rotation import rotator


@pytest.fixture
def clock(rotator, monkeypatch):
    r = rotator
    r.PROFILE.write_text(json.dumps(dict(ssh='test@host.invalid', remote_dir='/web', remote_private_dir='/private')))
    r.CONFIG.with_name('mbox.conf').write_text('[server]\npublic_url=https://host.invalid/base\n')
    c = SimpleNamespace(now=1000000, calls=[], units=[])
    monkeypatch.setattr(r, 'time', SimpleNamespace(time=lambda: c.now, sleep=lambda seconds: None))
    def remote(dry, mode):
        c.calls.append((dry, mode))
        return 'ROTATION_RESULT=dry_run workers=2' if dry else 'ROTATION_RESULT=restarted count=2'
    monkeypatch.setattr(r, 'remote_run', remote)
    monkeypatch.setattr(r, 'healthy', lambda: True)
    monkeypatch.setattr(r, 'subprocess', SimpleNamespace(run=lambda args, **kw: c.units.append(args),
                                                        SubprocessError=subprocess.SubprocessError))
    return c


def test_rc2_and_catch_up_after_reboot(rotator, clock, capsys):
    r = rotator
    r.CONFIG.write_text('{"enabled":true,"interval_hours":3}')
    assert r.configuration() == (True, 3, 'idle')
    r.deployed('test@host.invalid','/web','/private')
    clock.now += 4*86400 + 10
    r.run(['--enable','--mode','full'])
    assert r.configuration() == (True,24,'full')
    assert clock.calls == [(True,'full')]
    r.run(['--once'])
    assert r.read_state()['cycle'] == 4
    for _ in range(3):
        r.run(['--once'])
    assert clock.calls.count((False,'full')) == 1
    r.run(['--status'])
    status = capsys.readouterr().out
    for field in ('WORKERS=2','NEXT=1970','HEALTH=HTTP_200','RESTART=1970','DEPLOY=1970'):
        assert 'RELAY_ROTATION_'+field in status
    before = r.read_state()
    r.deployed('test@host.invalid','/other','/private')
    assert r.read_state() == before
    clock.now += 300
    r.deployed('test@host.invalid','/web','/private')
    assert r.read_state()['anchor'] == clock.now
    clock.now += 86399
    r.run(['--once'])
    assert clock.calls.count((False,'full')) == 1
    clock.now += 1
    r.run(['--once'])
    assert clock.calls.count((False,'full')) == 2
    r.run(['--disable'])
    assert clock.units[-1] == ['systemctl','disable','--now',r.TIMER]
    clock.now += 86400
    r.run(['--once'])
    assert clock.calls.count((False,'full')) == 2


def test_bounded_recovery_and_exclusion(rotator, clock, monkeypatch):
    r = rotator
    with r.exclusive(), pytest.raises(BlockingIOError):
        r.run(['--restart'])
    assert not clock.calls
    r.run(['--enable','--mode','full','--hours','1'])
    clock.now += 3600
    monkeypatch.setattr(r, 'healthy', lambda: False)
    with pytest.raises(RuntimeError, match='health_failed'):
        r.run(['--once'])
    assert clock.calls.count((False,'full')) == 2
    assert r.read_state()['error'] == 'health_failed'
    r.run(['--once'])
    assert clock.calls.count((False,'full')) == 2
    monkeypatch.setattr(r, 'healthy', lambda: True)
    r.run(['--restart'])
    assert clock.calls.count((False,'full')) == 3
    assert r.read_state()['error'] == ''


def test_safe_ssh_outage_and_uncertain_reply(rotator, clock, monkeypatch):
    r = rotator
    r.run(['--enable','--mode','full'])
    clock.now += 86400
    def outage(*args):
        raise RuntimeError('unreachable')
    monkeypatch.setattr(r, 'remote_run', outage)
    with pytest.raises(RuntimeError):
        r.run(['--once'])
    assert r.read_state()['error'] == 'ssh_preflight_failed'
    r.run(['--once'])
    clock.now += 120
    def lost(dry, mode):
        if not dry:
            outage()
    monkeypatch.setattr(r, 'remote_run', lost)
    with pytest.raises(RuntimeError):
        r.run(['--once'])
    assert r.read_state()['error'] == 'ssh_or_worker_unconfirmed'
    r.run(['--once'])
    assert r.read_state()['cycle'] == 1


def test_actual_health_path_and_retries(rotator, monkeypatch):
    r = rotator
    r.CONFIG.with_name('mbox.conf').write_text('[server]\npublic_url=https://host.invalid/base/\n')
    statuses = iter([500, 503, 200, 500, 500, 500])
    class Response:
        def __init__(self, host, port, timeout):
            assert host == 'host.invalid' and timeout == 7
        def request(self, method, path):
            assert (method,path) == ('GET','/base/health')
        def getresponse(self):
            return SimpleNamespace(status=next(statuses))
        def close(self):
            pass
    monkeypatch.setattr(r.http.client,'HTTPSConnection',Response)
    monkeypatch.setattr(r.time,'sleep',lambda delay: None)
    assert r.healthy()
    assert not r.healthy()


@pytest.mark.parametrize('proc_fd', [False, True])
def test_remote_pidfd_scope(rotator, tmp_path, proc_fd):
    # Three disposable processes built exclusively for this test. Never use a host relay.
    code = tmp_path / 'fixture.c'
    code.write_text('''#include <stdio.h>
#include <string.h>
#include <unistd.h>
int main(int argc, char **argv) {
    if (argc==2) {
        puts(strcmp(argv[1],"--check-config") ? "MBOX_FCGI_IDLE_ROTATE_V1" : "MBOX_RELAY_CONFIG_OK");
        return 0;
    }
    puts("ready"); fflush(stdout); pause();
}
''')
    exe = tmp_path / 'relay.fcgi'
    other = tmp_path / 'other'
    for path in (exe,other):
        subprocess.run(['cc','-o',str(path),str(code)], check=True)
        path.chmod(0o700)
    def remote(action):
        prefix = "import os\nif hasattr(os, 'pidfd_open'): del os.pidfd_open\n" if proc_fd else ''
        return subprocess.run([sys.executable,'-c',prefix+rotator.FULL,str(tmp_path),action,'full'],
                              timeout=15, text=True, capture_output=True)
    jobs = []
    try:
        for path in (exe,exe,other):
            p = subprocess.Popen([str(path)],stdout=subprocess.PIPE)
            jobs.append(p)
            assert p.stdout.readline() == b'ready\n'
        dry = remote('dry')
        if not hasattr(signal,'pidfd_send_signal'):
            assert dry.returncode and 'pidfd_unavailable' in dry.stderr
            return
        assert 'dry_run workers=2' in dry.stdout, dry.stderr
        assert all(p.poll() is None for p in jobs)
        exe.chmod(0o722)
        assert remote('run').returncode
        assert all(p.poll() is None for p in jobs)
        exe.chmod(0o700)
        done = remote('run')
        assert 'restarted count=2' in done.stdout, done.stderr
        assert all(p.wait(timeout=2)==-signal.SIGTERM for p in jobs[:2])
        assert jobs[2].poll() is None
    finally:
        for p in jobs:
            if p.poll() is None:
                p.terminate()
            p.wait(timeout=3)


def test_deploy_anchor_only_after_verified_health(rotator, clock, monkeypatch, tmp_path):
    from test_relay_secure_deploy import fixture_plan, m
    args, web, private, _, _ = fixture_plan(tmp_path,monkeypatch)
    rotator.PROFILE.write_text(json.dumps(dict(ssh=args.ssh,remote_dir=str(web),remote_private_dir=str(private))))
    monkeypatch.setattr(m,'rotation_module',lambda:rotator)
    monkeypatch.setattr(m,'require_root',lambda:None)
    def ssh(host,script,argv,data=None,**kwargs):
        if script==m._RELAY_SSH_DEPLOY:
            return 'DEPLOY_OK\nBACKUP_ID=20261104-203000-1234abcd\n'
        return 'ROLLBACK_OK'
    monkeypatch.setattr(m,'_relay_ssh_call',ssh)
    monkeypatch.setattr(m,'_relay_wait_public_health',lambda:None)
    m.relay_deploy(args)
    anchor=rotator.read_state()['deploy']
    assert anchor==clock.now
    clock.now+=1000
    args.skip_health_check=True
    m.relay_deploy(args)
    assert rotator.read_state()['anchor']==anchor
    args.skip_health_check=False
    def fail():
        raise RuntimeError('HTTP 500')
    monkeypatch.setattr(m,'_relay_wait_public_health',fail)
    with pytest.raises(SystemExit):
        m.relay_deploy(args)
    assert rotator.read_state()['anchor']==anchor


def test_admin_rotation_post_requires_session_csrf_and_fixed_arguments(monkeypatch):
    from email.message import Message
    from io import BytesIO
    from test_mbox_admin_preview import app
    admin=object.__new__(app.AdminConfig)
    admin.ctl='/usr/local/bin/mboxctl'
    monkeypatch.setattr(app,'ADMIN',admin)
    calls=[]
    def invoke(args,**kw):
        calls.append(args)
        return SimpleNamespace(returncode=0,stdout='RELAY_ROTATION_MODE=full\nunexpected output\n')
    monkeypatch.setattr(app.subprocess,'run',invoke)
    handler=object.__new__(app.Handler)
    handler.headers=Message()
    handler.path='/api/rotation'
    handler.headers['Content-Type']='application/json'
    handler.headers['Host']='localhost:8765'
    handler.respond=lambda status,body:(status,body)
    def post(op='enable',mode='full',hours=24):
        body=json.dumps(dict(op=op,mode=mode,hours=hours)).encode()
        handler.rfile=BytesIO(body)
        del handler.headers['Content-Length']
        handler.headers['Content-Length']=str(len(body))
        return handler.do_POST()
    assert post()[0]==401
    monkeypatch.setattr(app,'SESSIONS',{'test':dict(csrf='fixture',until=time.monotonic()+60)})
    handler.headers['Cookie']='mbox_admin=test'
    assert post()[0]==403
    handler.headers['X-MBox-CSRF']='fixture'
    for wrong in [dict(op='uninstall'),dict(mode='other'),dict(hours=0),dict(hours=True),dict(hours=169)]:
        assert post(**wrong)[0]==400
    assert not calls
    assert post()==(200,dict(lines=['RELAY_ROTATION_MODE=full']))
    assert calls[0][-8:]==[admin.ctl,'relay','rotation','enable','--mode','full','--hours','24']


def test_first_explicit_enable_is_daily_full(rotator, clock):
    assert rotator.configuration() == (False, 24, 'full')
    rotator.run(['--enable'])
    assert rotator.configuration() == (True, 24, 'full')
    assert clock.calls == [(True, 'full')]
    clock.now += 86399
    rotator.run(['--once'])
    assert clock.calls == [(True, 'full')]
    clock.now += 1
    rotator.run(['--once'])
    assert clock.calls.count((False, 'full')) == 1


def test_daily_from_origin_update_not_deploy(rotator, clock):
    r=rotator
    origin=clock.now
    r.run(['--origin-updated'])
    assert r.configuration()==(True,24,'full')
    clock.now+=3600
    r.deployed('test@host.invalid','/web','/private')
    assert r.read_state()['anchor']==origin
    clock.now=origin+86400
    r.run(['--once'])
    assert clock.calls.count((False,'full'))==1
    r.deployed('test@host.invalid','/web','/private')
    r.run(['--once'])
    assert clock.calls.count((False,'full'))==1
    r.run(['--disable'])
    clock.now+=200
    r.run(['--origin-updated'])
    assert r.configuration()==(False,24,'full')
    assert r.read_state()['anchor']==clock.now


def test_late_profile(rotator,clock):
    r=rotator
    orig=r.PROFILE.read_bytes()
    r.PROFILE.unlink()
    r.run(['--origin-updated'])
    assert not r.CONFIG.exists()
    r.PROFILE.write_bytes(orig)
    clock.now+=20
    r.run(['--enable'])
    assert r.read_state()['anchor']==clock.now-20
