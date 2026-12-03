from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'android/app/src'
JAVA = 'java/io/mbox/android'

def test_exclusive_diagnostics_source_sets():
    gradle = (ROOT / 'android/app/build.gradle').read_text()
    assert "orElse('false')" in gradle
    assert "java.srcDir(diagnostics == 'true' ? 'src/diagnostics/java' : 'src/noDiagnostics/java')" in gradle
    for name in ('UpdateTest.java', 'DiagnosticsPage.java'):
        assert not (SRC / 'main' / JAVA / name).exists()
        on = (SRC / 'diagnostics' / JAVA / name).read_text()
        off = (SRC / 'noDiagnostics' / JAVA / name).read_text()
        assert 'ENABLED = true' in on and 'ENABLED = false' in off
        assert all(token not in off for token in ('new Thread(', 'AlertDialog', 'NEXT_TEST', 'diagnosticsSnapshot', 'Network.openConnection'))
    main = (SRC / 'main' / JAVA / 'MainActivity.java').read_text()
    assert 'if (DiagnosticsPage.ENABLED) title.setOnClickListener' in main
    assert 'if (UpdateTest.ENABLED && state == null)' in main
    panel = (SRC / 'main' / JAVA / 'UpdatePanel.java').read_text()
    assert 'action.setVisibility(GONE)' in panel
    assert '"Close", "Закрыть"' in panel
