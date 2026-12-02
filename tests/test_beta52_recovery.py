from pathlib import Path
import subprocess
ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT/'android/app/src/main/java/io/mbox/android'

def test_protocol_recovery_policy(tmp_path):
    subprocess.run(['javac','--release','17','-d',str(tmp_path),str(JAVA/'ProtocolRecovery.java'),str(ROOT/'tests/Beta52RecoveryHarness.java')],check=True,timeout=30)
    result=subprocess.run(['java','-cp',str(tmp_path),'io.mbox.android.Beta52RecoveryHarness'],check=True,capture_output=True,text=True,timeout=10)
    assert 'Beta52Recovery OK' in result.stdout

def test_mbd3_auto_retry_wiring():
    service=(JAVA/'MBoxVpnService.java').read_text()
    exhausted=service.split('code=RECOVERY_EXHAUSTED"',1)[1].split('if (CoreDiagnostics.healthVerified',1)[0]
    assert 'terminalFailure = true' not in exhausted
    assert 'PREF_TERMINAL_FAILURE' not in exhausted
    assert 'ProtocolRecovery.expired(since, SystemClock.elapsedRealtime())' in service
    assert 'mbd3RecoverySince = 0;' in service
    assert service.count('new Thread(this::runSupervisor')==1
    assert 'if (freshAttemptFailed && !attemptVerified && !isScreenAsleep()' in service
    recovery=(ROOT/'client/mbd3_recovery.go').read_text()
    assert 'rejected >= mbd3ResumeRejectLimit' in recovery
    assert 'mbd3WallNow().Before(end)' in recovery
    assert 'mbd3WallNow().Before(until)' in recovery
    assert 'paths.quicFailed' in recovery
    assert 'm.confirmations < 2' in (ROOT/'client/mbd3_paths.go').read_text()
