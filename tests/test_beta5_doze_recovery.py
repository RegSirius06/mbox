"""Source contracts for screen-off recovery (device/Doze tests still required)."""
from pathlib import Path

SERVICE = (Path(__file__).resolve().parents[1] / 'android/app/src/main/java/io/mbox/android/MBoxVpnService.java').read_text()


def test_wake_resumes_recovery_not_only_connected_probes():
    receiver = SERVICE.split('wakeReceiver = new BroadcastReceiver()', 1)[1].split('IntentFilter wakeFilter', 1)[0]
    assert 'sleepRecoveryGate.notifyAll()' in receiver
    assert receiver.index('sleepRecoveryGate.notifyAll()') < receiver.index('if (state != State.CONNECTED && !(state == State.RECOVERING && mbd3Carriers != null)) return;')


def test_screen_off_failed_attempts_are_deferred_before_budget():
    part = SERVICE.split('// Screen-off network restrictions', 1)[1].split('int failedCycles = recoveryBudget.recordFailedCycle()', 1)[0]
    assert 'if (isScreenAsleep())' in part
    assert 'deferLabRetryDuringSleep(attemptNetworkGeneration, attemptSleepSignal)' in part
    defer = SERVICE.split('private void deferLabRetryDuringSleep(', 1)[1].split('private void maybeNotifyLabRecoveryDelayed()', 1)[0]
    assert 'sleepRecoverySignals.incrementAndGet();' in SERVICE
    assert 'LAB_SLEEP_RETRY_MS = 120_000' in SERVICE
    assert 'long attemptSleepSignal = sleepRecoverySignals.get();' in SERVICE
    assert 'SystemClock.uptimeMillis()' in defer
    assert 'sleepRecoveryGate.wait(left)' in defer
    assert 'attemptSleepSignal == sleepRecoverySignals.get()' in defer
    assert 'networkGeneration == underlyingChangeGeneration.get()' in defer
    assert 'RECOVERY_DEFERRED_SLEEP' in defer


def test_grace_warning_is_one_shot_not_a_terminal_error():
    notify = SERVICE.split('private void maybeNotifyLabRecoveryDelayed()', 1)[1].split('private void requestSwitch(', 1)[0]
    assert 'labWarningSent = true' in notify
    assert 'RECOVERY_GRACE_EXPIRED' in notify
    assert 'terminalFailure = true' not in notify
    assert 'PREF_TERMINAL_FAILURE' not in notify
    assert 'SystemClock.uptimeMillis() - labFailureSince' in SERVICE
    assert 'labWarningSent = false' in SERVICE
    assert 'RECOVERY_TERMINAL_30S' not in SERVICE
    monitor = (Path(__file__).resolve().parents[1] / 'android/app/src/main/java/io/mbox/android/UnderlyingNetworkMonitor.java').read_text()
    assert 'android.os.SystemClock.uptimeMillis()' in monitor


def test_real_recovery_budget_and_fail_closed_remain():
    assert 'if (recoveryBudget.exhausted()) {' in SERVICE
    retry = SERVICE.split('int failedCycles = recoveryBudget.recordFailedCycle();', 1)[1].split('long actualDelay', 1)[0]
    assert 'terminalFailure = true;' not in retry
    assert 'reconnectDelay = RECONNECT_MAX_MS;' in retry
    assert 'cleanupAllTransport' not in retry
    assert 'ensureFailClosedVpnInterface()' in SERVICE
    assert 'PowerManager' in SERVICE
    assert 'WakeLock' not in SERVICE


def test_lost_network_or_stop_wakes_sleep_waiter():
    network = SERVICE.split('networkMonitor = new UnderlyingNetworkMonitor(', 1)[1].split('    @Override', 1)[0]
    assert 'underlyingChangeGeneration.incrementAndGet();' in network
    assert 'sleepRecoveryGate.notifyAll();' in network
    stop = SERVICE.split('private void requestStop()', 1)[1].split('private synchronized void ensureFailClosedVpnInterface', 1)[0]
    assert 'sleepRecoveryGate.notifyAll();' in stop
