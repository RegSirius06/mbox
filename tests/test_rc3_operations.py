import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from types import SimpleNamespace
import pytest

ROOT=Path(__file__).resolve().parents[1]


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


web=load('operations','tools/mbox-admin/mbox_admin.py')
ctl=load('ops_cli','tools/mboxctl/mboxctl.py')
setup=load('setup_key','tools/setup-rotation-key.py')


def test_key_install_and_restrictions(tmp_path):
    home=tmp_path/'home'
    home.mkdir()
    d=home/'.ssh'
    d.mkdir(mode=0o700)
    auth=d/'authorized_keys'
    auth.write_text('other-key\n')
    auth.chmod(0o600)
    site=tmp_path/'web'
    site.mkdir()
    exe=site/'relay.fcgi'
    exe.write_text('#!/bin/sh\ncase "$1" in\n--rotation-capability) echo MBOX_FCGI_IDLE_ROTATE_V1;;\n--check-config) echo MBOX_RELAY_CONFIG_OK;;\nesac\n')
    exe.chmod(0o700)
    env=dict(os.environ,HOME=str(home))
    name='mbox-rotation-fixture.py'
    source='name=%r\npub=%r\nsource=%r\n'%(name,'ssh-ed25519 AAAAtest',setup.worker(str(site)))+setup.INSTALL
    for _ in range(2):
        subprocess.run([sys.executable,'-I','-'],input=source,text=True,env=env,check=True)
    assert auth.read_text().startswith('other-key\n')
    assert auth.read_text().count('restrict,command=')==1
    for cmd in ('mbox-rotation full dry','mbox-rotation idle dry','mbox-rotation full run','not-a-command','mbox-rotation full dry extra'):
        env['SSH_ORIGINAL_COMMAND']=cmd
        result=subprocess.run([sys.executable,'-I',str(d/name)],env=env,capture_output=True,text=True)
        if cmd.endswith(('dry','run')):
            if not hasattr(__import__('signal'),'pidfd_send_signal') and not Path('/usr/bin/python3.12').exists():
                assert 'pidfd_unavailable' in result.stderr
            else:
                assert result.returncode==0 and 'ROTATION_RESULT=' in result.stdout,result.stderr
        else:
            assert result.returncode and 'unexpected_command' in result.stderr


def test_key_transport(monkeypatch,tmp_path):
    r=setup.r
    key=tmp_path/'key'
    key.touch(mode=0o600)
    monkeypatch.setattr(r,'key_path',lambda:key)
    monkeypatch.setattr(r,'owned_file',lambda path:None)
    monkeypatch.setattr(r,'profile',lambda:('user@test.invalid','/web'))
    def check(cmd,**kwargs):
        assert cmd[-1]=='mbox-rotation full dry' and 'IdentitiesOnly=yes' in cmd
        assert 'StrictHostKeyChecking=yes' in cmd and kwargs['input']==b''
        return SimpleNamespace(returncode=255,stderr=b'Permission denied (publickey,password).',stdout=b'')
    monkeypatch.setattr(r.subprocess,'run',check)
    with pytest.raises(r.RotationError,match='ssh_publickey'):
        r.remote_run(True,'full')
    assert r.remote_error(SimpleNamespace(returncode=1,stderr=b'ROTATION_REFUSED=pidfd_unavailable'))=='pidfd_unavailable'


def test_controls(monkeypatch):
    admin=object.__new__(web.AdminConfig)
    calls=[]
    def invoke(*args):
        calls.append(args)
        return json.dumps(dict(device_limit=2,device_used=1,traffic_limit_bytes=2**61,traffic_used_bytes=42,reasons=[]))
    admin.run=invoke
    data=dict(id='alice',devices=2,bytes=str(2**61),op='set')
    with pytest.raises(ValueError):
        admin.execute('limits',data)
    data['confirm_id']='alice'
    for override in [dict(devices=True),dict(devices=65),dict(bytes=str(2**63)),dict(op='rotate'),dict(id='-x'),dict(bytes='-1')]:
        with pytest.raises(ValueError):
            admin.execute('limits',dict(data,**override))
    assert not calls
    assert admin.execute('limits',data)['traffic_limit_bytes']==str(2**61)
    assert calls[-1]==('user','limits','alice','--devices','2','--bytes',str(2**61))
    for op in ('reset-devices','reset-traffic'):
        admin.execute('limits',dict(data,op=op))
        assert calls[-1]==('user','limits','alice','--'+op)
    assert admin.execute('limits',dict(id='alice',op='status'))['device_used']=='1'


def test_operations_bind_to_parser():
    admin=object.__new__(web.AdminConfig)
    parser=ctl.make_parser()
    fields=dict(archive='mbox-backup-20261220-012345.tar.gz',id='alice',newid='bob',egress='dk',fingerprint='ab'*32)
    for op in admin.execute('catalog',{})['ops']:
        if op['key'] in ('profile','rollback'):
            continue
        data=dict(key=op['key'],params={k:fields.get(k,v[0] if isinstance(v,list) else v) for k,(_,v) in op['fields'].items()})
        if op['confirm']:
            with pytest.raises(ValueError):
                web.operation_args(data)
            data['confirm']=op['key']
        parser.parse_args(web.operation_args(data))
    for key,params in [('choose',dict(theme='../web')),('list',dict(path='/etc')),('command',{}),('verify-copy',dict(archive='../test')),('restart',dict(args=['x']))]:
        with pytest.raises(ValueError):
            web.operation_args(dict(key=key,confirm=key,params=params))


def test_rename_revokes_old_subscription(tmp_path,monkeypatch):
    db=tmp_path/'users.db'
    def connect():
        return sqlite3.connect(db)
    with connect() as con:
        con.executescript("""CREATE TABLE users(id TEXT PRIMARY KEY,label TEXT,updated_at TEXT);
        INSERT INTO users VALUES('alice','alice','');
        CREATE TABLE subscription_tokens(user_id TEXT,revoked_at INTEGER);
        CREATE TABLE subscription_primary(user_id TEXT);
        INSERT INTO subscription_tokens VALUES('alice',NULL);
        INSERT INTO subscription_primary VALUES('alice');""")
    monkeypatch.setattr(ctl,'db_connect',connect)
    monkeypatch.setattr(ctl,'require_root',lambda:None)
    monkeypatch.setattr(ctl,'get_user',lambda uid:None)
    monkeypatch.setattr(ctl,'sync_user_credential',lambda uid:None)
    ctl.user_rename(SimpleNamespace(id='alice',new_id='bob'))
    with connect() as con:
        assert con.execute('SELECT revoked_at FROM subscription_tokens').fetchone()[0]
        assert con.execute('SELECT * FROM subscription_primary').fetchall()==[]


def test_backup_selection_ignores_symlinks(tmp_path):
    other=tmp_path/'data'
    other.touch()
    (tmp_path/'mbox-backup-fake.tar.gz').symlink_to(other)
    assert ctl.backup_files(tmp_path)==[]


def test_relay_profiles(tmp_path,monkeypatch):
    profile=dict(ssh='relay@test.invalid',remote_dir='/srv/web',remote_private_dir='/srv/private')
    class Saved:
        def __init__(self,path):
            self.path=path
        def is_file(self): return True
        def is_symlink(self): return False
        def stat(self): return SimpleNamespace(st_uid=0,st_mode=0o600)
        def read_bytes(self): return json.dumps(profile).encode()
    monkeypatch.setattr(web,'Path',Saved)
    for key in ('profile','rollback'):
        data=dict(key=key,confirm=key,params={} if key=='profile' else dict(backupid='latest'))
        args=ctl.make_parser().parse_args(web.operation_args(data))
        assert args.ssh==profile['ssh'] and args.remote_dir=='/srv/web'
        profile['ssh']='-o Invalid'
        with pytest.raises(ValueError):
            web.operation_args(data)
        profile['ssh']='relay@test.invalid'


@pytest.mark.parametrize('code, out, err, expected', [
    (1,b'',b"TypeError: __init__() got an unexpected keyword argument 'capture_output'",'remote_python_old'),
    (2,b'',b"python3: can't open file '/home/secret'",'remote_helper_missing'),
    (1,b'',b'OSError: [Errno 38] Function not implemented','remote_syscall_unavailable'),
    (1,b'',b'ProcessLookupError: [Errno 3] No such process','worker_changed'),
    (1,b'',b'ROTATION_REFUSED=worker_changed','worker_changed'),
    (255,b'',b'Permission denied (publickey,password).','ssh_publickey'),
    (0,b'',b'','empty_reply'),
    (1,b'ROTATION_RESULT=dry_run workers=2',b'','remote_exit_1'),
    (0,b'hello\nROTATION_RESULT=dry_run workers=1\n',b'','malformed_result'),
    (0,b'ROTATION_RESULT=dry_run workers=1\nROTATION_RESULT=dry_run workers=2\n',b'','malformed_result')
])
def test_refuse_unconfirmed_reply(monkeypatch,tmp_path,code,out,err,expected):
    r=setup.r
    monkeypatch.setattr(r,'key_path',lambda:tmp_path/'not-configured')
    monkeypatch.setattr(r,'profile',lambda:('user@test.invalid','/web'))
    monkeypatch.setattr(r.subprocess,'run',lambda *a,**kw: SimpleNamespace(
        returncode=code,stdout=out,stderr=err+b'\nsecret-data'))
    with pytest.raises(r.RotationError) as e:
        r.remote_run(True,'full')
    assert str(e.value)==expected


def test_el8_forced_command_uses_isolated_interpreter(tmp_path):
    import ast
    import signal
    if not hasattr(signal, 'pidfd_send_signal'):
        pytest.skip('Linux Python with pidfd_send_signal required')
    source=setup.worker(str(tmp_path))
    # The initial interpreter parses the entire file before switching.
    ast.parse(source, feature_version=(3,6))
    exe=tmp_path/'relay.fcgi'
    exe.write_text('#!/bin/sh\ncase "$1" in\n--rotation-capability) echo MBOX_FCGI_IDLE_ROTATE_V1;;\n--check-config) echo MBOX_RELAY_CONFIG_OK;;\nesac\n')
    exe.chmod(0o700)
    script=tmp_path/'worker.py'
    # Simulate the EL8 pair: old default Python, then a Python without pidfd_open.
    alt=tmp_path/'python3.12'
    alt.symlink_to(sys.executable)
    stub="""import sys, os, signal
if sys.executable != %r:
    del signal.pidfd_send_signal
elif hasattr(os, 'pidfd_open'):
    del os.pidfd_open
assert sys.flags.isolated
""" % str(alt)
    script.write_text(stub+source.replace("'/usr/bin/python3.12'",repr(str(alt))))
    for mode in ('idle','full'):
        env=dict(os.environ,SSH_ORIGINAL_COMMAND='mbox-rotation '+mode+' dry')
        proc=subprocess.run([sys.executable,'-I',str(script)],env=env,capture_output=True,text=True,timeout=10)
        assert proc.returncode==0 and proc.stdout.strip()=='ROTATION_RESULT=dry_run workers=0',proc.stderr
    script.write_text("import signal\ndef refused(*args): raise PermissionError()\nsignal.pidfd_send_signal=refused\n"+source)
    proc=subprocess.run([sys.executable,'-I',str(script)],env=env,capture_output=True,text=True,timeout=10)
    assert proc.returncode!=0 and 'ROTATION_REFUSED=pidfd_unavailable' in proc.stderr


def test_panel_parameters_and_old_open_tabs():
    parser = ctl.make_parser()
    def parse(key, **params):
        return parser.parse_args(web.operation_args(dict(key=key, confirm=key, params=params)))
    assert parse('logs').lines == 80
    assert parse('logs', lines='350').lines == 350
    assert parse('bench').requests == 40
    bench = parse('bench', requests='12', rps='3', concurrency='1', timeout='7')
    assert (bench.requests, bench.rps, bench.concurrency, bench.timeout, bench.confirm) == (12,3,1,7,True)
    assert parse('cover-seed', hours='12', seed='0').seed == 0
    assert parse('cover-simulate', hours='12').seed is None
    expiry = parse('expiry-days', id='alice', days='15')
    assert expiry.func is ctl.user_expiry and expiry.days == 15
    with pytest.raises(ValueError):
        web.operation_args(dict(key='bench',params={}))
    with pytest.raises(ValueError):
        parse('bench', requests='500', rps='1', concurrency='2', timeout='5')
    for key, maximum in web.OP_LIMITS.items():
        for invalid in [True, 1, '01', '-1', '1.0', '1 --help', str(maximum+1)]:
            with pytest.raises(ValueError):
                web.op_field(key, invalid)
        assert web.op_field(key, str(maximum)) == str(maximum)


def test_cli_commands_have_a_panel_location_or_exception():
    import argparse
    def commands(parser, path=()):
        for option in parser._actions:
            if isinstance(option, argparse._SubParsersAction):
                for name, child in option.choices.items():
                    yield from commands(child, path + (name,))
                return
        yield ' '.join(path)
    for lang in ('docs', 'docs/ru'):
        table = [line.split('|')[1] for line in (ROOT/lang/'ADMIN.md').read_text().splitlines()
                 if line.startswith('| `')]
        for name in commands(ctl.make_parser()):
            assert any(f'`{name}`' in cell for cell in table), (lang, name)
