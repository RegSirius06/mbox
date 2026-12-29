from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'


def test_diagnostics_and_flag_parser(tmp_path):
    subprocess.run(['javac', '--release', '17', '-d', str(tmp_path),
                    str(JAVA/'CoreDiagnostics.java'), str(JAVA/'ProfileFlag.java'),
                    str(ROOT/'tests/Beta51DiagnosticsHarness.java')], check=True, timeout=30)
    p = subprocess.run(['java', '-cp', str(tmp_path), 'io.mbox.android.Beta51DiagnosticsHarness'],
                       check=True, capture_output=True, text=True, timeout=10)
    assert 'Beta51Diagnostics OK' in p.stdout


def test_local_stats_and_exit_flags_wiring():
    service = (JAVA/'MBoxVpnService.java').read_text()
    assert 'diagnostics.acceptStats(line, SystemClock.elapsedRealtime())' in service
    assert 'CoreDiagnostics diagnostics = new CoreDiagnostics()' in service
    assert 'onEvent.accept(fatalEvent)' in service
    assert 'if (event.startsWith("CORE_FATAL_")) CoreDiagnostics.lastFatal = event' in service
    subs = (JAVA/'SubscriptionStore.java').read_text()
    assert subs.count('ProfileFlag.label(name)') == 2
    assert 'ProfileFlag.label(item.name)' in (JAVA/'MainActivity.java').read_text()
    assert 'ProfileFlag.forExit' not in subs
    assert '-X main.coreBuild=$VERSION-$REVISION' in (ROOT/'android/tools/build-core.sh').read_text()
