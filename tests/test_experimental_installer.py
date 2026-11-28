"""Host regression guards for separated experimental installer."""
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
INSTALL=(ROOT/'install.sh').read_text()
CTL=(ROOT/'tools/mboxctl/mboxctl.py').read_text()
LAB=(ROOT/'tools/install-experimental.sh').read_text()
HEALTH=(ROOT/'tools/staging-health.py').read_text()


def test_installer_routes_explicit_lab_without_running_production_operations():
    assert '7) Install isolated experimental Origin' in INSTALL
    needle='exec bash "$ROOT/tools/install-experimental.sh" "$@"'
    assert INSTALL.count(needle)==1
    assert INSTALL.index(needle) < INSTALL.index('for opt in "$@"; do')
    assert 'SERVICE = os.environ.get("MBOX_SERVICE", "mbox-server.service")' in CTL
    assert 'grp.getgrnam(os.environ.get("MBOX_GROUP", "mbox"))' in CTL
    assert 'os.environ.get("MBOX_COVER_STATUS"' in CTL


def test_lab_has_separate_defaults_and_never_targets_production():
    assert 'PORT=19449' in LAB
    assert 'UPSTREAM=127.0.0.1:19080' in LAB
    assert 'LAB_ROOT="/opt/mbox-$NAME"' in LAB
    assert 'SERVICE="mbox-$NAME.service"' in LAB
    assert 'MBOX_SERVICE=' in LAB and 'MBOX_STATE=' in LAB and 'MBOX_ETC=' in LAB
    assert 'systemctl daemon-reload' in LAB
    assert '"$BIN/mboxctl" "${init_args[@]}"' in LAB
    assert 'systemctl restart mbox-server' not in LAB
    assert 'tools/relay-setup.sh' not in LAB
    assert 'No public HTTPS/QUIC/REG.RU ingress' in LAB
    assert 'hmac.new(secret, msg, hashlib.sha256)' in HEALTH


def test_lab_check_is_read_only_and_rejects_reserved_paths():
    def run(*args):
        return subprocess.run(['bash', str(ROOT/'tools/install-experimental.sh'), '--check', *args],
                              text=True, capture_output=True, timeout=10)
    good=run('--name','qa','--root','/srv/qa-staging','--port','19599')
    assert good.returncode == 0, good.stderr
    assert 'Service: mbox-qa.service' in good.stdout
    bad=run('--root','/var/lib/mbox')
    assert bad.returncode != 0
    overlap=run('--port','18449')
    assert overlap.returncode != 0
    bad_name=run('--name','mbox;shutdown')
    assert bad_name.returncode != 0
