"""Static guards complement device and traffic-level tests; they are not substitutes."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'android/app/src/main/java/io/mbox/android'


def test_update_checks_on_activity_open_without_vpn_dependency():
    service = (SRC / 'MBoxVpnService.java').read_text()
    main = (SRC / 'MainActivity.java').read_text()
    update = (SRC / 'ReleaseUpdates.java').read_text()
    assert 'ReleaseUpdates.maybeCheck(this);' in service
    assert 'ReleaseUpdates.maybeCheck(this);' in main
    assert 'network.openConnection(new URL(url), Proxy.NO_PROXY)' in update
    assert 'UnderlyingNetworkMonitor.selectPreferredNetwork(' in update
    assert 'State.CONNECTED' not in update
    assert 'RETRY_MS = 60_000L' in update
    assert 'lastSuccessElapsed' in update
    assert 'new Notification.Builder' not in update
    assert 'ReleaseUpdates.available(activity)' in (SRC / 'UpdatePanel.java').read_text()


def test_https_idle_is_event_driven_not_polled():
    down = (ROOT / 'client/downlink.go').read_text()
    health = (ROOT / 'client/health.go').read_text()
    assert 't.waitForDownWake()' in down
    assert 'func (t *tunnel) waitForDownWake() bool' in down
    assert 'httpsPassive := os.Getenv("MBOX_PASSIVE_HTTPS") == "1"' in down
    assert 'if httpsPassive {' in down
    assert 'camouflage.Timing.IdleMinMS' in down  # QUIC push still polled
    assert 'func (t *tunnel) healthLoop' not in health
    assert 'healthIdleInterval' in health  # QUIC health preserved
    assert 'healthWake' in (ROOT / 'client/mbd3_recovery.go').read_text()


def test_terminal_is_persisted_and_user_restart_clears_it():
    service = (SRC / 'MBoxVpnService.java').read_text()
    assert 'MBOX_MBD3_CARRIERS' in service
    assert 'PREF_TERMINAL_FAILURE' in service
    assert 'recoveryBudget.recordFailedCycle()' in service
    assert 'while (terminalFailure && desiredRunning)' in service
    assert 'recoveryBudget.manualRetry()' in service
    verified = service.split('Process process = startCoreTransport();', 1)[1].split('updateState(State.CONNECTED', 1)[0]
    assert 'clearRecoveryFailuresAfterVerified();' in verified
    reset = service.split('private void clearRecoveryFailuresAfterVerified()', 1)[1].split('private boolean awaitUnderlyingNetworkIfNeeded()', 1)[0]
    assert 'recoveryBudget.verified();' in reset
    assert '.putInt(PREF_FAILED_CYCLES, 0).commit()' in reset
    assert 'reconnectDelay' not in reset
    assert 'if (connectedFor >= STABLE_CONNECTION_MS)' in service
