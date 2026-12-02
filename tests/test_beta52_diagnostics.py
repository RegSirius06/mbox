from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'


def test_mbd3_journal(tmp_path):
    subprocess.run(['javac', '--release', '17', '-d', str(tmp_path),
                    str(JAVA/'CoreDiagnostics.java'), str(JAVA/'Mbd3EventDiagnostics.java'),
                    str(ROOT/'tests/Beta52DiagnosticsHarness.java')], check=True, timeout=30)
    p = subprocess.run(['java', '-cp', str(tmp_path), 'io.mbox.android.Beta52DiagnosticsHarness'],
                       check=True, capture_output=True, text=True, timeout=10)
    assert 'Beta52Diagnostics OK' in p.stdout


def test_passive_journal_wiring_without_resource_sampling():
    service = (JAVA/'MBoxVpnService.java').read_text()
    assert 'mbd3Events.accept(line, SystemClock.elapsedRealtime())' in service
    assert service.index('if (!valid || terminalFailure || stopping.get() || switching.get()) continue;') < service.index('mbd3Events.verified(verifiedMbd3Path, verifiedMbd3Generation)')
    assert 'VPN_TUN_ESTABLISHED' in service and 'VPN_TUN_CLOSED' in service
    assert 'ResourceDiagnostics' not in service
    assert 'resourceEvent(' not in service
    assert 'resourceEvent(' not in (JAVA/'QuicLabTransport.java').read_text()
    assert 'resourceEvent(' not in (JAVA/'CoreDiagnostics.java').read_text()
    assert 'Resource samples:' not in (JAVA/'MainActivity.java').read_text()
    assert not (JAVA/'ResourceDiagnostics.java').exists()
    assert not (ROOT/'common/procdiag').exists()
    for path in ('client/main.go', 'native-quic/main.go', 'go.mod', 'native-quic/go.mod', '.github/workflows/ci.yml'):
        assert 'procdiag' not in (ROOT/path).read_text(), path
    assert 'diagnostics.acceptStats(line, SystemClock.elapsedRealtime())' in service
