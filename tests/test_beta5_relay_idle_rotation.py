"""Optional relay rotation: disabled by default and never a blind mass kill."""
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def rotator(tmp_path, monkeypatch):
    path = ROOT / 'tools/mbox-relay-rotation.py'
    spec = importlib.util.spec_from_file_location('mbox_relay_optional_rotation', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'CONFIG', tmp_path / 'rotation.json')
    monkeypatch.setattr(module, 'PROFILE', tmp_path / 'profile.json')
    monkeypatch.setattr(module, 'STATE', tmp_path / 'state' / 'last_success')
    monkeypatch.setattr(module, 'key_path', lambda: tmp_path / 'rotation-key')
    # Production requires root-owned state. Simulate only that ownership for
    # this unprivileged tmp_path; retain checks for directory/file permissions.
    monkeypatch.setattr(module, 'owned_file', lambda path: None)
    monkeypatch.setattr(module.os, 'geteuid', lambda: 0)
    real_stat = Path.stat
    real_fstat = os.fstat

    def state_dir_stat(path, *args, **kwargs):
        info = real_stat(path, *args, **kwargs)
        if path == module.STATE.parent:
            return SimpleNamespace(st_uid=0, st_mode=info.st_mode)
        return info

    def state_file_fstat(fd):
        info = real_fstat(fd)
        try:
            is_state = os.readlink(f'/proc/self/fd/{fd}') == str(module.STATE)
        except OSError:
            is_state = False
        if is_state:
            return SimpleNamespace(st_uid=0, st_mode=info.st_mode)
        return info

    monkeypatch.setattr(Path, 'stat', state_dir_stat)
    monkeypatch.setattr(module.os, 'fstat', state_file_fstat)
    return module


def test_default_off_and_no_remote_call(rotator, monkeypatch, capsys):
    def forbidden(*args):
        raise AssertionError('disabled rotation must not connect to REG.RU')
    monkeypatch.setattr(rotator, 'remote_run', forbidden)
    monkeypatch.setattr(rotator.sys, 'argv', ['rotation', '--once'])
    rotator.run()
    assert 'RELAY_ROTATION_DISABLED' in capsys.readouterr().out
    assert not rotator.STATE.exists()


def test_config_bounds_and_types(rotator):
    for item in ({'enabled': 1, 'interval_hours': 3},
                 {'enabled': True, 'interval_hours': True},
                 {'enabled': False, 'interval_hours': 0},
                 {'enabled': False, 'interval_hours': 169},
                 {'enabled': False, 'interval_hours': 3, 'token': 'secret'}):
        rotator.CONFIG.write_text(json.dumps(item))
        with pytest.raises(ValueError):
            rotator.settings()
    rotator.CONFIG.write_text(json.dumps({'enabled': True, 'interval_hours': 3}))
    assert rotator.settings() == (True, 3)


def test_one_signal_per_configured_interval(rotator, monkeypatch, capsys):
    rotator.CONFIG.write_text(json.dumps({'enabled': True, 'interval_hours': 3}))
    calls = []
    def remote(dry):
        calls.append(dry)
        return 'ROTATION_RESULT=signal_sent count=1 other_workers=1'
    monkeypatch.setattr(rotator, 'remote_run', remote)
    monkeypatch.setattr(rotator.sys, 'argv', ['rotation', '--once'])
    rotator.run()
    assert calls == [False]
    assert rotator.STATE.exists()
    rotator.run()
    assert calls == [False]
    assert 'RELAY_ROTATION_NOT_DUE' in capsys.readouterr().out


def test_no_workers_does_not_record_rotation(rotator, monkeypatch):
    rotator.CONFIG.write_text(json.dumps({'enabled': True, 'interval_hours': 1}))
    monkeypatch.setattr(rotator, 'remote_run', lambda dry: 'ROTATION_RESULT=no_eligible_worker')
    monkeypatch.setattr(rotator.sys, 'argv', ['rotation', '--once'])
    rotator.run()
    assert rotator.STATE.read_text() == ''


def test_remote_call_is_batch_only_and_no_ssh_passwords(rotator, monkeypatch):
    rotator.PROFILE.write_text(json.dumps({
        'ssh': 'account@example.org', 'remote_dir': '/var/www/account/data/www/example.org',
    }))
    def subprocess_run(args, **kw):
        assert args[0] == 'ssh'
        assert '-i' not in args and kw['input']  # No dedicated key in this fixture.
        assert 'BatchMode=yes' in args
        assert 'StrictHostKeyChecking=yes' in args
        assert 'account@example.org' in args
        assert b'origin-hmac.key' not in kw['input']
        assert b'password' not in kw['input']
        return SimpleNamespace(returncode=0, stdout=b'ROTATION_RESULT=dry_run workers=2\n', stderr=b'')
    monkeypatch.setattr(rotator.subprocess, 'run', subprocess_run)
    assert 'dry_run' in rotator.remote_run(True)


def test_old_relay_or_changed_worker_never_signalled(rotator):
    source = rotator.REMOTE
    assert 'MBOX_FCGI_IDLE_ROTATE_V1' in source
    assert 'pidfd_open' in source and 'pidfd_send_signal' in source
    assert 'signal.SIGUSR1' in source
    assert 'SIGKILL' not in source and 'SIGTERM' not in source
    assert 'st_ino' in source and 'st_uid' in source
    assert 'workers[0]' in source
