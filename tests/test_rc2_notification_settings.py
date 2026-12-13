"""Notification UI source contracts; actual banner delivery needs a phone."""
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'
HELPER = (JAVA / 'NotificationSettings.java').read_text()


def test_notification_channels_preserve_user_settings():
    alert = HELPER.split('static NotificationChannel alertChannel', 1)[1].split('private static void ensureChannels', 1)[0]
    assert 'if (existing != null) return existing;' in alert
    assert 'NotificationManager.IMPORTANCE_HIGH' in alert
    assert 'enableVibration(true)' in alert
    assert 'RingtoneManager.TYPE_NOTIFICATION' in alert
    assert 'NotificationManager.IMPORTANCE_LOW' in HELPER
    assert 'deleteNotificationChannel(' not in HELPER
    assert 'setBypassDnd(' not in HELPER
    assert 'setFullScreenIntent(' not in HELPER
    manifest = ET.parse(ROOT / 'android/app/src/main/AndroidManifest.xml').getroot()
    permissions = {e.get('{http://schemas.android.com/apk/res/android}name') for e in manifest.findall('uses-permission')}
    assert 'android.permission.POST_NOTIFICATIONS' in permissions
    assert 'android.permission.VIBRATE' in permissions
    assert 'android.permission.SYSTEM_ALERT_WINDOW' not in permissions


def test_notification_checks_available_without_diagnostics():
    activity = (JAVA / 'MainActivity.java').read_text()
    assert 'NotificationSettings.show(this)' in activity
    assert 'NotificationSettings.addGuideAction(this, card)' in activity
    assert 'ACTION_CHANNEL_NOTIFICATION_SETTINGS' in HELPER
    assert 'EXTRA_CHANNEL_ID' in HELPER
    assert 'ACTION_APP_NOTIFICATION_SETTINGS' in HELPER
    assert 'getImportance()' in HELPER
    assert 'shouldVibrate()' in HELPER and 'getSound()' in HELPER
    assert 'Allow floating notifications' in HELPER
    assert 'NOTIFICATION_BANNER_USER_CONFIRMED' in HELPER
    assert 'NOTIFICATION_BANNER_USER_NOT_SEEN' in HELPER


def test_test_banner_is_separate_and_uses_actual_alert_channel():
    settings = (JAVA / 'StabilitySettings.java').read_text()
    service = (JAVA / 'MBoxVpnService.java').read_text()
    assert 'NotificationSettings.alertChannel(c, manager, CHANNEL)' in settings
    assert 'NotificationSettings.alertChannel(this, manager, NotificationSettings.RECOVERY_CHANNEL)' in service
    assert 'NotificationSettings.postTest(c, CHANNEL)' in settings
    assert 'manager.notify(TEST_TAG, TEST_ID' in HELPER
    assert 'manager.cancel(TEST_TAG, TEST_ID)' in HELPER
    assert 'new Notification.Builder(c, channel)' in HELPER
    assert '.setTimeoutAfter(30_000L)' in HELPER
    assert 'last_offer' not in HELPER and 'last_wifi_offer' not in HELPER
    assert 'StabilitySettings.set(' not in HELPER
    assert 'sendSignal(' not in HELPER and 'startService(' not in HELPER


def test_notification_settings_are_native_pages():
    activity = (JAVA / 'MainActivity.java').read_text()
    page = HELPER.split('static void show(MainActivity a)', 1)[1].split('static void addGuideAction', 1)[0]
    help_page = HELPER.split('private static void help(MainActivity a)', 1)[1].split('// A real local notification', 1)[0]
    assert 'MainActivity.Page.NOTIFICATIONS' in page
    assert 'a.openPage(' in page and 'a.addPageAction(' in page
    assert 'new AlertDialog' not in page and '.setItems(' not in page
    assert 'MainActivity.Page.NOTIFICATION_HELP' in help_page
    assert 'new AlertDialog' not in help_page
    assert 'if (guideVisible) renderGuide(); else showSettingsHome();' in activity
    assert 'currentPage != Page.NOTIFICATIONS && currentPage != Page.NOTIFICATION_HELP' in activity
    assert 'if (currentPage == Page.NOTIFICATIONS) NotificationSettings.show(this);' in activity
