from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "android/app/src/main/java/io/mbox/android"


def test_removed_https_first_override_and_authenticated_connection():
    settings = (JAVA / "TransportSettings.java").read_text()
    service = (JAVA / "MBoxVpnService.java").read_text()
    policy = (JAVA / "TransportPolicy.java").read_text()
    assert 'HTTPS_FIRST' not in settings
    assert 'exponential-backoff' not in settings
    assert 'static final long FAILBACK_MAX_MS = 300_000L;' in policy
    assert 'TransportSettings.configure(this, transportPolicy)' in service
    assert service.index('Process process = startCoreTransport(path, mbd3Mode);') < service.index(
        'transportPolicy.connected(requestedMode, path, attemptNetworkGeneration, connectedAt);')


def test_verified_status_not_overwritten_by_core_log_reader():
    service = (JAVA / "MBoxVpnService.java").read_text()
    reader = service.split('private void readCoreLog(', 1)[1].split('private void waitForCore(', 1)[0]
    assert reader.count('verified.getCount() != 0 && process == mbox && desiredRunning') == 2
    health = reader.split('if (CoreDiagnostics.healthVerified(line))', 1)[1].split('if (verified.getCount() != 0 && process == mbox && desiredRunning)', 1)[0]
    assert 'verified.countDown()' in health
    assert health.count('updatePhase(') == 1
    assert health.index('if (!valid || terminalFailure || stopping.get() || switching.get()) continue;') < health.index('if (verified.getCount() == 0)')
    assert health.index('if (verified.getCount() == 0)') < health.index('updatePhase("Encrypted remote session verified via " + activeTransport);')
    assert health.index('updatePhase(') < health.index('verified.countDown()')
    assert 'updatePhase("Encrypted remote session verified via " + path);' in service

    assert 'if (!valid || terminalFailure || stopping.get() || switching.get()) continue;' in health
    assert health.index('if (!valid || terminalFailure || stopping.get() || switching.get()) continue;') < health.index('verified.countDown()')
