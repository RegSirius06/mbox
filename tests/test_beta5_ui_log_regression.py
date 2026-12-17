"""Source contract checks: these do not replace Android instrumented tests."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = (ROOT / 'android/app/src/main/java/io/mbox/android/MainActivity.java').read_text()
SERVICE = (ROOT / 'android/app/src/main/java/io/mbox/android/MBoxVpnService.java').read_text()
MONITOR = (ROOT / 'android/app/src/main/java/io/mbox/android/UnderlyingNetworkMonitor.java').read_text()
DIRECT = (ROOT / 'android/app/src/main/java/io/mbox/android/DirectProfiles.java').read_text()
LOGS = (ROOT / 'android/app/src/main/java/io/mbox/android/MBoxEventLog.java').read_text()
SUB = (ROOT / 'android/app/src/main/java/io/mbox/android/SubscriptionStore.java').read_text()


def test_profile_picker_always_visible():
    block = MAIN.split('private void chooseLocationFromHome()', 1)[1].split('private void selectDirectProfile', 1)[0]
    assert 'if (!vpnStopped()) return;' not in block
    assert 'DirectProfiles.list(this)' in block
    assert 'SubscriptionStore.ids(this)' in block
    assert 'Import another profile' in block
    assert 'requestProfileSelection' in MAIN
    assert 'ACTION_SWITCH_DIRECT' in SERVICE
    assert 'ACTION_SWITCH_SUBSCRIPTION' in SERVICE
    assert 'ProfileStore.commitCandidate(c, candidate)' in DIRECT


def test_existing_direct_migrates():
    assert 'readDirectForMigration' in DIRECT and 'readDirectForMigration' in SUB
    assert 'CredentialVault.encryptToFile(pending, link)' in DIRECT
    assert 'StandardCopyOption.ATOMIC_MOVE' in DIRECT
    assert 'if (!validId(id)' in DIRECT


def test_no_redundant_transport_lab_ui():
    diagnostics = (ROOT / 'android/app/src/main/java/io/mbox/android/TransportSettings.java').read_text()
    assert 'Transport laboratory' not in MAIN + diagnostics
    assert 'private void showTransportDialog()' not in MAIN + diagnostics
    assert 'Transport settings' in diagnostics
    assert 'UDP routing (developer)' not in diagnostics
    assert 'UDP Lab: STUN through VPN' not in diagnostics


def test_stop_does_not_block_android_main_thread():
    stop = SERVICE.split('private void requestStop()', 1)[1].split('private synchronized void ensureFailClosedVpnInterface', 1)[0]
    assert 'State.STOPPING' in stop
    assert 'new Thread(() ->' in stop
    assert stop.index('new Thread(() ->') < stop.index('cleanupAllTransport();')
    assert 'stopping.compareAndSet(false, true)' in stop
    assert 'stopping.get()' in SERVICE
    assert 'case STOPPING' in MAIN
    assert 'case SWITCHING' in MAIN
    assert 'updateState(State.SWITCHING' in SERVICE


def test_lab_recovery_grace_is_warning_not_terminal_and_remains_fail_closed():
    # The 30s literal was intentionally replaced by a bounded per-Lab setting.
    assert 'LAB_DEFAULT_GRACE_MINUTES = 15' in SERVICE
    assert 'private long labFailureWindowMs()' in SERVICE
    assert 'return recoveryGraceMinutes(this) * 60_000L;' in SERVICE
    assert 'SystemClock.uptimeMillis() - labFailureSince >= labFailureWindowMs()' in SERVICE
    assert 'if (labDeadlineExceeded()) {' not in SERVICE
    assert 'int failedCycles = recoveryBudget.recordFailedCycle();' in SERVICE
    assert 'awaitUsableNetwork(remaining)' in SERVICE
    assert 'network = monitor.awaitUsableNetwork();' in SERVICE
    assert 'wait(left)' in MONITOR
    block = SERVICE.split('private void maybeNotifyLabRecoveryDelayed()', 1)[1].split('private void requestSwitch(', 1)[0]
    assert 'RECOVERY_GRACE_EXPIRED' in block
    assert 'labWarningSent = true' in block
    assert 'terminalFailure = true' not in block
    assert 'State.FAILED' not in block
    assert 'cleanupAllTransport()' not in block
    assert 'terminateLabRecovery' not in SERVICE


def test_private_bounded_manual_journal():
    assert 'MAX_FILE = 512 * 1024' in LOGS
    assert 'new ArrayBlockingQueue<>(256)' in LOGS
    assert '"previous.log"' in LOGS
    assert 'stamp.atZone(ZoneOffset.UTC).toLocalDate()' in LOGS
    diagnostics = (ROOT / 'android/app/src/main/java/io/mbox/android/TransportSettings.java').read_text()
    assert 'Intent.ACTION_CREATE_DOCUMENT' in MAIN
    assert 'Intent.ACTION_CREATE_DOCUMENT' not in diagnostics
    assert 'this::exportEventLogs' in MAIN
    assert 'MBoxEventLog.export' in MAIN
    assert 'MBoxEventLog.clear' not in diagnostics
    assert 'MBoxEventLog.clear' in MAIN
    assert 'if (request == EVENT_LOG_EXPORT_REQUEST)' in MAIN
    assert 'DiagnosticsPage.ENABLED && request == EVENT_LOG_EXPORT_REQUEST' not in MAIN
    assert 'openOutputStream(target, "wt")' in LOGS
    assert 'Pattern.compile("[A-Z0-9_:-]{1,96}")' in (ROOT / 'android/app/src/main/java/io/mbox/android/JournalRecord.java').read_text()
    assert 'JournalRecord.format(label' in LOGS
    assert 'mbox://'+'' not in LOGS


def test_existing_recovery_budget_preserved_from_actual_beta5():
    assert 'private final RecoveryBudget recoveryBudget = new RecoveryBudget();' in SERVICE
    assert 'recoveryBudget.recordFailedCycle()' in SERVICE
    assert 'recoveryBudget.exhausted()' in SERVICE
    assert 'PREF_TERMINAL_FAILURE' in SERVICE
    assert 'synchronized (recoveryGate) { recoveryGate.notifyAll(); }' in SERVICE
    assert 'if (recoveryBudget.exhausted()) {' in SERVICE
    assert 'labTerminal' not in SERVICE


def test_async_service_destroy_and_profile_snapshot_lock():
    block = SERVICE.split('public void onDestroy()', 1)[1].split('public void onRevoke()', 1)[0]
    assert 'if (!stopping.get()) requestStop();' in block
    assert 'cleanupAllTransport();' not in block
    switch = SERVICE.split('private void requestSwitch(', 1)[1].split('private static long jitteredReconnectDelay',1)[0]
    assert 'synchronized (this)' in switch
    assert 'recoveryBudget.manualRetry();' in switch
    assert 'if (!desiredRunning || stopping.get()) return;' in switch
