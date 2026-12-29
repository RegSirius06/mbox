"""Host-JDK marker allowlist and source wiring; device tests are separate."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "android/app/src/main/java/io/mbox/android"


def test_fatal_reason_parser(tmp_path):
    subprocess.run(["javac", "-d", str(tmp_path), str(JAVA / "CoreExitReason.java"),
                    str(ROOT / "tests/CoreExitReasonHarness.java")], check=True, timeout=30)
    p = subprocess.run(["java", "-cp", str(tmp_path), "io.mbox.android.CoreExitReasonHarness"],
                       check=True, capture_output=True, text=True, timeout=10)
    assert "CoreExitReason OK" in p.stdout


def test_core_exit_and_failback_wiring():
    s = (JAVA / "MBoxVpnService.java").read_text()
    assert 'CoreExitReason.eventLabel(line)' in s
    assert 'onEvent.accept(fatalEvent)' in s and 'MBoxEventLog.event(this, event)' in s
    assert s.index('logReader.join(500)') < s.index('throw new Exception(exited)')
    assert 'generation != observedNetworkGeneration' in s
    assert '"CORE_EXIT_UNEXPECTED_ZERO"' in s
    assert '"CORE_EXIT_NETWORK_CHANGE"' in s
    assert 'carriers.refresh(network, !isScreenAsleep())' in s
    assert 'boolean expectedNetworkRestart = underlyingChangeGeneration.get() != attemptNetworkGeneration;' in s
    assert 'ensureFailClosedVpnInterface();' in s
    main = (ROOT / 'client/main.go').read_text()
    assert 'serveCoreListener(ln, t.fatalErr, sigCh, t.closeRemote, t.handleLocal)' in main
    assert 'logCoreFailure(err)' in main
    assert 'log.Fatalf("FATAL: %v", err)' in (ROOT / 'client/core_lifecycle.go').read_text()
