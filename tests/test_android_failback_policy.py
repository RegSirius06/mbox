"""Host regression for real policy plus source boundaries; not an Android leak audit."""
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "android/app/src/main/java/io/mbox/android"


def test_real_failback_policy():
    paths = (ROOT / "client/mbd3_paths.go").read_text()
    assert 'm.confirmations < 2' in paths
    assert 'context.WithTimeout(ctx, 5*time.Second)' in paths
    assert 'm.quicFailed(' in paths


def test_recovery_races_despite_failback_cooldown():
    paths = (ROOT / "client/mbd3_paths.go").read_text()
    choose = paths.split('func (m *mbd3PathManager) choose(', 1)[1].split('func (m *mbd3PathManager) quicFailed(', 1)[0]
    assert 'm.nextProbe' not in choose
    assert 'return raceMBD3Recovery(ctx, cs, m.probe, m.previous, m.retryOtherThan)' in choose
    failback = paths.split('func (m *mbd3PathManager) shouldReplace(', 1)[1]
    assert 'mbd3WallNow().Before(m.nextProbe)' in failback
    assert '!d.Failback' in failback
    assert 'm.confirmations < 2' in failback


def test_failback_boundary_contract():
    service = (JAVA / "MBoxVpnService.java").read_text()
    bridge = (JAVA / "QuicLabTransport.java").read_text()
    native = (ROOT / "native-quic/main.go").read_text()
    assert 'QuicFailback' not in service
    assert 'carriers.refresh(network, !isScreenAsleep())' in service
    assert 'new QuicSocketProtector(network)' in bridge
    assert native.index('requireNumericRemoteOnAndroid(remoteURL.Host)') < native.index('if *probe {')
    assert native.index('quicHTTPClientWithProtection(') < native.index('if *probe {')
    assert 'context.WithTimeout(context.Background(), 6*time.Second)' in native
