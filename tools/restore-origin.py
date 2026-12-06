#!/usr/bin/env python3
"""Restore the Origin software set from a trusted local installer backup."""
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tarfile
import tempfile

FILES = (
    'usr/local/bin/mbox-server', 'usr/local/bin/mboxctl',
    'usr/local/bin/mbox-client', 'usr/local/bin/mbox-key',
    'usr/local/bin/mbox-link', 'usr/local/lib/mbox/relay.fcgi',
)
SERVICE = 'mbox-server.service'


def private(path, directory=False):
    try:
        st = path.lstat()
    except OSError:
        return False
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    return kind(st.st_mode) and st.st_uid == os.geteuid() and not st.st_mode & 0o077


def stage(archive, target):
    """Copy only expected regular files; never extract archive paths or links."""
    with tarfile.open(archive, 'r:gz') as tf:
        for name in FILES:
            matches = [m for m in tf.getmembers() if m.name == name]
            if len(matches) != 1 or not matches[0].isfile():
                raise ValueError(f'backup missing/unsafe software member: {name}')
            member = matches[0]
            if not 0 < member.size <= 128 * 1024 * 1024:
                raise ValueError(f'backup member size invalid: {name}')
            dest = target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tf.extractfile(member) as src, dest.open('xb') as dst:
                shutil.copyfileobj(src, dst)
            dest.chmod(0o755)


def run(*args):
    subprocess.run(args, check=True)


def version(cli):
    return subprocess.check_output([str(cli), 'version'], text=True).strip()


def replace_software(source, root=Path('/')):
    for name in FILES:
        dest = root / name
        with tempfile.NamedTemporaryFile(dir=dest.parent, prefix='.mbox-restore-', delete=False) as f:
            temp = Path(f.name)
            try:
                with (source / name).open('rb') as src:
                    shutil.copyfileobj(src, f)
                f.flush()
                os.fchmod(f.fileno(), 0o755)
                os.fsync(f.fileno())
                f.close()
                os.replace(temp, dest)
            finally:
                temp.unlink(missing_ok=True)


def verify():
    run('systemctl', 'is-active', '--quiet', SERVICE)
    run('mboxctl', 'config', 'validate')
    if subprocess.check_output(['mboxctl', 'db', 'check'], text=True).strip() != 'ok':
        raise RuntimeError('SQLite integrity check failed')
    run('mboxctl', 'doctor')
    pid = int(subprocess.check_output(['systemctl', 'show', '-p', 'MainPID', '--value', SERVICE]))
    if pid <= 0 or not os.path.samefile(f'/proc/{pid}/exe', '/usr/local/bin/mbox-server'):
        raise RuntimeError('running Origin is not the restored executable')



def activate(candidate, old, saved):
    try:
        run('systemctl', 'stop', SERVICE)
        replace_software(candidate)
        run('systemctl', 'start', SERVICE)
        verify()
    except BaseException:
        print('Restore failed; attempting to recover previous software.', flush=True)
        try:
            run('systemctl', 'stop', SERVICE)
            replace_software(old)
            run('systemctl', 'start', SERVICE)
            verify()
        except BaseException as error:
            raise SystemExit(f'Automatic recovery not confirmed; inspect {saved}: {error}') from error
        raise SystemExit('Restore failed; previous software restored.')
    print('RESTORE_OK: Origin software restored; current state preserved.')

def main():
    if os.geteuid() != 0 or not os.isatty(0):
        raise SystemExit('Run as root in an interactive terminal.')
    os.umask(0o077)
    backups = sorted((p for p in Path('/root').glob('mbox-preinstall-*/files.tar.gz')
                      if private(p.parent, directory=True) and private(p)), reverse=True)
    if not backups:
        print('No private installer software backups found. Nothing changed.')
        return
    print('Restore Origin software only (current configuration, users, keys and subscriptions stay unchanged).')
    for i, p in enumerate(backups, 1):
        print(f'  {i}) {p.parent.name}')
    choice = input('Choose backup [0 cancels]: ').strip()
    choices = {str(i): p for i, p in enumerate(backups, 1)}
    if choice in ('', '0'):
        print('Cancelled. Nothing changed.')
        return
    if choice not in choices:
        raise SystemExit('Invalid backup selection. Nothing changed.')
    archive = choices[choice]
    with tempfile.TemporaryDirectory(prefix='mbox-restore-', dir='/root') as tmp:
        candidate = Path(tmp) / 'candidate'
        stage(archive, candidate)
        cli = candidate / 'usr/local/bin/mboxctl'
        current_cli = Path('/usr/local/bin/mboxctl')
        if version(cli) != version(current_cli):
            raise SystemExit('Cross-release rollback requires manual coordinated migration. Nothing changed.')
        run(str(cli), 'config', 'validate')
        for name in FILES:
            if not stat.S_ISREG((Path('/') / name).lstat().st_mode):
                raise SystemExit(f'Current file is not regular: /{name}')
        run('go', 'version', '-m', str(candidate / 'usr/local/bin/mbox-server'))
        print(f'Selected: {archive.parent.name}. Origin will restart; active sessions will disconnect.')
        print('Confirm this revision is compatible with the current clients and configuration; versionName alone is insufficient.')
        if input('Type RESTORE to proceed: ').strip() != 'RESTORE':
            print('Cancelled. Nothing changed.')
            return
        run('mboxctl', 'backup', 'create')
        saved = Path(tempfile.mkdtemp(prefix='mbox-preinstall-rollback.', dir='/root'))
        with tarfile.open(saved / 'files.tar.gz', 'x:gz') as tf:
            for name in FILES:
                tf.add(Path('/') / name, arcname=name, recursive=False)
        old = Path(tmp) / 'old'
        stage(saved / 'files.tar.gz', old)
        print(f'Pre-restore software backup: {saved}', flush=True)
        activate(candidate, old, saved)


if __name__ == '__main__':
    main()
