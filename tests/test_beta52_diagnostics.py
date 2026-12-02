from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'


def test_mbd3_journal_and_native_resource_parser(tmp_path):
    subprocess.run(['javac', '--release', '17', '-d', str(tmp_path),
                    str(JAVA/'CoreDiagnostics.java'), str(JAVA/'Mbd3EventDiagnostics.java'),
                    str(ROOT/'tests/Beta52DiagnosticsHarness.java')], check=True, timeout=30)
    p = subprocess.run(['java', '-cp', str(tmp_path), 'io.mbox.android.Beta52DiagnosticsHarness'],
                       check=True, capture_output=True, text=True, timeout=10)
    assert 'Beta52Diagnostics OK' in p.stdout


def test_resource_and_journal_wiring():
    service = (JAVA/'MBoxVpnService.java').read_text()
    sample = (JAVA/'ResourceDiagnostics.java').read_text()
    assert 'scheduleWithFixedDelay(this::sample, 0, 5, TimeUnit.MINUTES)' in sample
    assert 'if (context == null) return;' in sample
    assert 'Debug.getMemoryInfo(memory)' in sample
    assert 'BATTERY_PROPERTY_CHARGE_COUNTER' in sample and 'BATTERY_PROPERTY_CURRENT_AVERAGE' in sample
    assert 'RES_DEVICE_BATTERY_PCT_' in sample and 'RES_DEVICE_CURRENT_AVG_UA_' in sample
    assert 'newWakeLock(' not in sample and 'AlarmManager' not in sample
    assert 'resources.start();' in service and 'resources.close();' in service
    assert 'mbd3Events.accept(line, SystemClock.elapsedRealtime())' in service
    assert service.index('if (!valid || terminalFailure || stopping.get() || switching.get()) continue;') < service.index('mbd3Events.verified(verifiedMbd3Path, verifiedMbd3Generation)')
    assert 'VPN_TUN_ESTABLISHED' in service and 'VPN_TUN_CLOSED' in service
    assert 'CoreDiagnostics.resourceEvent(line, "CORE")' in service
    assert 'CoreDiagnostics.resourceEvent(line, "QUIC")' in (JAVA/'QuicLabTransport.java').read_text()
    assert 'procdiag.Start("CORE")' in (ROOT/'client/main.go').read_text()
    assert 'procdiag.Start("QUIC")' in (ROOT/'native-quic/main.go').read_text()
