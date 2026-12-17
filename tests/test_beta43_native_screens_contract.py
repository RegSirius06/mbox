"""Beta.4.3 UI safety contract: real page navigation, hidden debug, tap-to-open."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACT = (ROOT / 'android/app/src/main/java/io/mbox/android/MainActivity.java').read_text()
VPN = (ROOT / 'android/app/src/main/java/io/mbox/android/MBoxVpnService.java').read_text()


def test_settings_profiles_traffic_are_pages():
    assert 'MBOX_BETA43_NATIVE_SCREENS' in ACT
    for name in ('showSettingsHome', 'showProfileHub'):
        src = ACT.split('private void ' + name + '() {', 1)[1].split('\n    private ', 1)[0]
        assert 'openPage(' in src, name
        assert 'new AlertDialog.Builder' not in src, name
    diagnostics = (ROOT / 'android/app/src/main/java/io/mbox/android/TrafficPage.java').read_text()
    assert 'a.openPage(' in diagnostics
    assert 'MainActivity.Page.TRAFFIC' in diagnostics
    assert 'TrafficPage.show(this)' in ACT
    assert 'setContentView(scroll)' in ACT
    assert 'void onBackPressed()' in ACT


def test_no_easter_egg_reaches_privileged_controls():
    for marker in ('diagnosticTaps','DiagnosticsPage','showDiagnostics','firstEasterTapAt',
                   'tap seven times for diagnostics','title.setOnClickListener','UpdateTest.begin'):
        assert marker not in ACT
    assert 'this::exportEventLogs' in ACT
    assert 'showSettingsHome()' in ACT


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
    diagnostics = (ROOT / 'android/app/src/diagnostics/java/io/mbox/android/SupportDetails.java').read_text()
    assert 'getNotificationChannelId()' in diagnostics
    assert 'channel.getImportance()' in diagnostics
    assert 'nm.getActiveNotifications()' in diagnostics
    assert 'MBoxVpnService.ACTION_OPEN_STATUS.equals(intent.getAction())' in ACT
