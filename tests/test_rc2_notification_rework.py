from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "android/app/src/main/java/io/mbox/android"


def test_recommendations_follow_physical_network_and_actual_failures():
    advice = (JAVA / "MaintenanceAdvice.java").read_text()
    service = (JAVA / "MBoxVpnService.java").read_text()
    assert "WIFI_DELAY_MS" not in advice
    assert "AUTO_WINDOW_MS = 600_000L" in advice
    assert "MANUAL_WINDOW_MS = 300_000L" in advice
    assert "LONG_RECOVERY_MS = 60_000L" in advice
    assert "maintenanceAdvice.observe(this, connectivityManager, current, false)" in service
    assert "maintenanceAdvice.observe(this, connectivityManager, network" in service
    assert "maintenanceAdvice.failure(this, connectivityManager, monitor, byUser)" in service
    assert "recordCarrierLoss(true)" in service
    assert "recordCarrierLoss(false)" in service
    assert "offered = StabilitySettings.notifyOffer" in advice
    assert "maintenanceAdvice.sampleRecovery" in service
    assert "maintenanceAdvice.sampleConnected" in service
    assert "MAINTENANCE_AUTO_RECOVERY_FAILURE" in advice
    assert "AlarmManager" not in advice and "WakeLock" not in advice


def test_alert_channels_are_versioned_and_heads_up_eligible():
    settings = (JAVA / "NotificationSettings.java").read_text()
    stability = (JAVA / "StabilitySettings.java").read_text()
    service = (JAVA / "MBoxVpnService.java").read_text()
    assert 'STABILITY_CHANNEL = "mbox-stability-v2"' in settings
    assert 'RECOVERY_CHANNEL = "mbox-recovery-v2"' in settings
    assert "NotificationManager.IMPORTANCE_HIGH" in settings
    assert "setPriority(Notification.PRIORITY_HIGH)" in settings
    assert "NotificationSettings.alertChannel(this, manager, NotificationSettings.RECOVERY_CHANNEL)" in service
    assert "NotificationSettings.alertChannel(c, manager, CHANNEL)" in stability
    assert "setOnlyAlertOnce(true)" not in stability
    assert "last_offer_v2" not in stability and "last_wifi_offer_v2" not in stability
    assert "manager.cancel(ID);" in stability


def test_test_banner_is_not_covered_by_confirmation_dialog():
    settings = (JAVA / "NotificationSettings.java").read_text()
    test = settings.split("private static void testBanner", 1)[1]
    assert "postDelayed" in test
    assert "}, 6_000L);" in test
    assert "NOTIFICATION_BANNER_USER_CONFIRMED" in test
    assert "NOTIFICATION_BANNER_USER_NOT_SEEN" in test
