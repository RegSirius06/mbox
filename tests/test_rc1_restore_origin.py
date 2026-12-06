from pathlib import Path
import importlib.util
import io
import tarfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('restore_origin', ROOT / 'tools/restore-origin.py')
restore = importlib.util.module_from_spec(spec)
spec.loader.exec_module(restore)


def archive(path, *, unsafe=False, duplicate=False):
    with tarfile.open(path, 'w:gz') as tf:
        for name in restore.FILES:
            member = tarfile.TarInfo(name)
            if unsafe and name == restore.FILES[0]:
                member.type = tarfile.SYMTYPE
                member.linkname = '/etc/shadow'
                tf.addfile(member)
            else:
                member.size = len(name)
                tf.addfile(member, io.BytesIO(name.encode()))
                if duplicate and name == restore.FILES[0]:
                    tf.addfile(member, io.BytesIO(name.encode()))
        member = tarfile.TarInfo('../../escape')
        member.size = 1
        tf.addfile(member, io.BytesIO(b'x'))


def test_software_restore_never_extracts_state_or_other_paths(tmp_path):
    p = tmp_path / 'files.tar.gz'
    archive(p)
    stage = tmp_path / 'stage'
    restore.stage(p, stage)
    target = tmp_path / 'target'
    for name in restore.FILES:
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b'old')
    db = target / 'var/lib/mbox/users.db'
    db.parent.mkdir(parents=True)
    db.write_bytes(b'live state')
    restore.replace_software(stage, target)
    assert db.read_bytes() == b'live state'
    assert all((target / name).read_text() == name for name in restore.FILES)
    assert not (tmp_path / 'escape').exists()
    assert not (stage / 'escape').exists()


@pytest.mark.parametrize('kw', [{'unsafe': True}, {'duplicate': True}])
def test_rejects_unsafe_or_ambiguous_software_members(tmp_path, kw):
    p = tmp_path / 'files.tar.gz'
    archive(p, **kw)
    with pytest.raises(ValueError):
        restore.stage(p, tmp_path / 'stage')


def test_failed_activation_recovers_previous_software(monkeypatch, tmp_path):
    calls = []
    candidate, old = tmp_path / 'candidate', tmp_path / 'old'
    monkeypatch.setattr(restore, 'run', lambda *args: calls.append(args))
    monkeypatch.setattr(restore, 'replace_software', lambda p: calls.append(p))
    def verify():
        calls.append('verify')
        if calls.count('verify') == 1:
            raise RuntimeError('simulated failed service check')
    monkeypatch.setattr(restore, 'verify', verify)
    with pytest.raises(SystemExit, match='previous software restored'):
        restore.activate(candidate, old, tmp_path)
    assert calls == [
        ('systemctl', 'stop', restore.SERVICE), candidate,
        ('systemctl', 'start', restore.SERVICE), 'verify',
        ('systemctl', 'stop', restore.SERVICE), old,
        ('systemctl', 'start', restore.SERVICE), 'verify',
    ]


def test_menu_separates_remote_deploy_and_restore():
    script = (ROOT / 'install.sh').read_text()
    assert '8) exec bash "$ROOT/tools/relay-setup.sh" --saved-or-new ;;' in script
    assert '9) exec python3 "$ROOT/tools/restore-origin.py" ;;' in script
    relay = (ROOT / 'tools/relay-setup.sh').read_text()
    assert relay.index('mboxctl relay deploy --dry-run') < relay.index('Type DEPLOY:') < relay.index('exec mboxctl relay deploy')
