"""Beta.4.3 UI safety contract: real page navigation, hidden debug, tap-to-open."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACT = (ROOT / 'android/app/src/main/java/io/mbox/android/MainActivity.java').read_text()
VPN = (ROOT / 'android/app/src/main/java/io/mbox/android/MBoxVpnService.java').read_text()


def test_settings_profiles_diagnostics_are_pages_not_popups():
    assert 'MBOX_BETA43_NATIVE_SCREENS' in ACT
    for name in ('showSettingsHome', 'showProfileHub'):
        src = ACT.split('private void ' + name + '() {', 1)[1].split('\n    private ', 1)[0]
        assert 'openPage(' in src, name
        assert 'new AlertDialog.Builder' not in src, name
    diagnostics = (ROOT / 'android/app/src/diagnostics/java/io/mbox/android/DiagnosticsPage.java').read_text().split('void show() {', 1)[1].split('private void showRecoveryGraceDialog()', 1)[0]
    assert 'a.openPage(' in diagnostics
    assert 'new AlertDialog.Builder' not in diagnostics
    assert 'if (DiagnosticsPage.ENABLED) diagnostics.show()' in ACT
    assert 'setContentView(scroll)' in ACT
    assert 'void onBackPressed()' in ACT


def test_debug_only_via_hidden_easter_egg():
    assert 'if (++diagnosticTaps >= 7)' in ACT
    diagnostics = (ROOT / 'android/app/src/diagnostics/java/io/mbox/android/DiagnosticsPage.java').read_text()
    assert 'diagnosticsView.setText(diagnosticsSnapshot())' in diagnostics
    assert 'if (DiagnosticsPage.ENABLED) title.setOnClickListener' in ACT
    assert 'tap seven times for diagnostics' not in ACT
    menu = ACT.split('private void showSettingsHome()', 1)[1].split('private void showProfileHub()', 1)[0]
    assert 'this::showDiagnostics' not in menu


def test_notification_intent_and_channel_diagnostics():
    assert 'ACTION_OPEN_STATUS' in VPN
    assert '.setAction(ACTION_OPEN_STATUS)' in VPN
    builder = (ROOT / 'android/app/src/main/java/io/mbox/android/VpnNotification.java').read_text()
    assert 'setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE)' in builder
    assert 'VpnNotification.build(this, CHANNEL_ID, text, notificationOpenIntent(), notificationStopIntent(), notificationReconnectIntent())' in VPN
    for name in ('ensureForeground', 'publishNotification'):
        src = VPN.split('private void ' + name + '(String text) {', 1)[1].split('\n    private ', 1)[0]
        assert 'buildVpnNotification(text)' in src
    assert '.setContentIntent(open)' in builder
    assert '.setOngoing(true)' in builder
    assert '.setOnlyAlertOnce(true)' in builder
    diagnostics = (ROOT / 'android/app/src/diagnostics/java/io/mbox/android/DiagnosticsPage.java').read_text()
    assert 'getNotificationChannelId()' in diagnostics
    assert 'channel.getImportance()' in diagnostics
    assert 'manager.getActiveNotifications()' in diagnostics
    assert 'MBoxVpnService.ACTION_OPEN_STATUS.equals(intent.getAction())' in ACT
