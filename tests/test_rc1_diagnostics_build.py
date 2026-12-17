from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'android/app/src'
JAVA = 'java/io/mbox/android'

def test_exclusive_diagnostics_source_sets():
    gradle=(ROOT / "android/app/build.gradle").read_text()
    assert "orElse('false')" in gradle
    assert "java.srcDir(diagnostics == 'true' ? 'src/diagnostics/java' : 'src/noDiagnostics/java')" in gradle
    assert not list(SRC.rglob("DiagnosticsPage.java"))
    assert not list(SRC.rglob("UdpLabProbe.java"))
    assert len(list(SRC.rglob("UpdateTest.java")))==1
    assert "ENABLED = false" in (SRC / 'main' / JAVA / 'UpdateTest.java').read_text()
    on=(SRC / 'diagnostics' / JAVA / 'SupportDetails.java').read_text()
    off=(SRC / 'noDiagnostics' / JAVA / 'SupportDetails.java').read_text()
    for label in ('Channel importance=', 'Last probe RTT=', 'VPN notification posted='):
        assert label in on and label not in off
    for token in ('new Thread(', 'AlertDialog', 'NEXT_TEST', 'diagnosticsSnapshot', 'openConnection('):
        assert token not in off+on
    assert 'action.setVisibility(GONE)' in (SRC / 'main' / JAVA / 'UpdatePanel.java').read_text()
