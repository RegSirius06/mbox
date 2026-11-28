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
    assert 'MBoxVpnService.setRecoveryGraceMinutes(this, values[index])' in U
    assert 'final int[] values = {1, 5, 15, 30}' in U


def test_no_terminal_before_grace():
    block = S.split('if (labDeadlineExceeded()) {', 1)[1].split('int failedCycles', 1)[0]
    assert 'recordFailedCycle()' not in block
    assert 'int failedCycles = recoveryBudget.recordFailedCycle()' in S
    assert 'terminalFailure = true;' in S
    assert 'LAB_SLEEP_RETRY_MS = 120_000' in S


def test_no_static_30_second_warning_and_localized_notice():
    block = S.split('private void maybeNotifyLabRecoveryDelayed()', 1)[1].split('private void requestSwitch(', 1)[0]
    assert 'RECOVERY_GRACE_EXPIRED' in block
    assert 'RECOVERY_DELAYED_30S' not in S
    assert 'No connection for ' in block
    assert 'Нет связи ' in block
    assert 'UiLanguage.text(this' in block
    assert '.setSmallIcon(R.drawable.ic_mbox_tile)' in block


def test_debug_only_control_and_no_polling():
    diagnostics = U.split('private void showDiagnostics()', 1)[1].split('private void confirmClearEventLogs()', 1)[0]
    assert 'if (AppRuntime.udpLabEnabled(this))' in diagnostics
    assert 'this::showRecoveryGraceDialog' in diagnostics
    assert 'AlarmManager' not in S
    assert 'WakeLock' not in S
