"""Regression contracts: long metro grace + localized notifications + bounded configuration.

Static tests only; runtime/UI tests still required on Android.
"""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
S = (ROOT / "android/app/src/main/java/io/mbox/android/MBoxVpnService.java").read_text()
U = (ROOT / "android/app/src/main/java/io/mbox/android/MainActivity.java").read_text()


def test_default_15_min_and_bounded_lab_selector():
    assert 'LAB_DEFAULT_GRACE_MINUTES = 15' in S
    assert 'minutes == 1 || minutes == 5 || minutes == 15 || minutes == 30' in S
    assert 'private long labFailureWindowMs()' in S
    diagnostics = (ROOT / 'android/app/src/diagnostics/java/io/mbox/android/DiagnosticsPage.java').read_text()
    assert 'MBoxVpnService.setRecoveryGraceMinutes(a, values[index])' in diagnostics
    assert 'final int[] values = {1, 5, 15, 30}' in diagnostics


def test_warning_grace_does_not_stop_recovery_after_fifteen_cycles():
    assert 'int failedCycles = recoveryBudget.recordFailedCycle();' in S
    retry = S.split('// Screen-off network restrictions', 1)[1].split('long actualDelay', 1)[0]
    assert retry.index('if (isScreenAsleep())') < retry.index('int failedCycles = recoveryBudget.recordFailedCycle();')
    assert 'if (labDeadlineExceeded()) {' not in retry
    assert 'if (recoveryBudget.exhausted()) {' in retry
    assert 'terminalFailure = true;' not in retry
    assert 'reconnectDelay = RECONNECT_MAX_MS;' in retry


def test_no_static_30_second_warning_and_localized_notice():
    block = S.split('private void maybeNotifyLabRecoveryDelayed()', 1)[1].split('private void requestSwitch(', 1)[0]
    assert 'RECOVERY_GRACE_EXPIRED' in block
    assert 'RECOVERY_DELAYED_30S' not in S
    assert 'No connection for ' in block
    assert 'Нет связи ' in block
    assert 'UiLanguage.text(this' in block
    helper = S.split('private void recoveryNotification(', 1)[1].split('private void notifyDegradedRecovery()', 1)[0]
    assert '.setSmallIcon(R.drawable.ic_mbox_tile)' in helper
    assert 'recoveryNotification(UiLanguage.text' in block


def test_debug_only_control_and_no_polling():
    diagnostics = (ROOT / 'android/app/src/diagnostics/java/io/mbox/android/DiagnosticsPage.java').read_text().split('void show() {', 1)[1].split('private void showRecoveryGraceDialog()', 1)[0]
    assert 'if (AppRuntime.udpLabEnabled(a))' not in diagnostics
    assert 'this::showRecoveryGraceDialog' in diagnostics
    assert 'AlarmManager' not in S
    assert 'WakeLock' not in S
