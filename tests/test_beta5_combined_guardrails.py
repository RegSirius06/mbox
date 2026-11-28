"""Additional source-level guardrails for the combined beta.5 Lab experiment.

These checks are NOT Android instrumentation tests or battery measurements.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT / "android/app/src/main/java/io/mbox/android"
SERVICE = (ANDROID / "MBoxVpnService.java").read_text()
UI = (ANDROID / "MainActivity.java").read_text()
DIRECT = (ANDROID / "DirectProfiles.java").read_text()


def test_warning_logged_once_and_not_terminal_by_clock_alone():
    section = SERVICE.split("private void maybeNotifyLabRecoveryDelayed()", 1)[1].split(
        "private void requestSwitch(", 1
    )[0]
    assert section.count('MBoxEventLog.event(this, "RECOVERY_GRACE_EXPIRED")') == 1
    assert "terminalFailure = true" not in section
    assert "RECOVERY_TERMINAL_30S" not in SERVICE
    assert "labWarningSent = true" in section


def test_notification_failures_do_not_abort_supervisor():
    section = SERVICE.split("private void maybeNotifyLabRecoveryDelayed()", 1)[1].split(
        "private void requestSwitch(", 1
    )[0]
    helper = SERVICE.split('private void recoveryNotification(', 1)[1].split('private void notifyTerminalRecoveryFailure()', 1)[0]
    assert 'if (manager == null) return;' in helper
    assert 'recoveryNotification(' in section
    assert helper.index("try {") < helper.index("manager.createNotificationChannel(")
    assert "catch (RuntimeException unavailable)" in helper
    assert "Log.w(TAG, \"Recovery notification unavailable\")" in helper


def test_wake_diagnostics_are_event_based_and_do_not_reset_terminal():
    receiver = SERVICE.split("wakeReceiver = new BroadcastReceiver()", 1)[1].split(
        "IntentFilter wakeFilter", 1
    )[0]
    assert "RECOVERY_WAKE_SIGNAL" in receiver
    assert "sleepRecoveryGate.notifyAll()" in receiver
    assert "terminalFailure = false" not in receiver
    assert "recoveryBudget.manualRetry()" not in receiver
    assert "AlarmManager" not in SERVICE
    assert "WakeLock" not in SERVICE


def test_active_import_only_adds_encrypted_candidate():
    segment = UI.split("private void importLink(String value) {", 1)[1].split(
        "private void showImportError(", 1
    )[0]
    active = segment.split("if (MBoxVpnService.getState() != MBoxVpnService.State.STOPPED) {", 1)[1].split(
        "} else {", 1
    )[0]
    assert "DirectProfiles.store(this, value);" in active
    assert "ProfileStore.commitCandidate(this, candidate)" not in active
    assert "SubscriptionStore.saveDirect(this, value)" not in active
    assert 'MBoxEventLog.event(this, "PROFILE_SAVED_INACTIVE")' in active
    assert 'CredentialVault.encryptToFile(pending, link)' in DIRECT
