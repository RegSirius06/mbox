"""Cross-check status, UI and journal wiring. Device rendering still needs acceptance."""
from pathlib import Path
import re

JAVA = Path(__file__).resolve().parents[1] / "android/app/src/main/java/io/mbox/android"


def test_reconnect_uses_the_service_action_and_keeps_lockdown_paused():
    ui = (JAVA / "MainActivity.java").read_text()
    service = (JAVA / "MBoxVpnService.java").read_text()
    click = ui.split("reconnectButton.setOnClickListener", 1)[1].split("animatePress(reconnectButton)", 1)[0]
    row = (JAVA / "ProfileActions.java").read_text()
    assert "profileActions.addView(reconnectButton, reconnectLayout)" in row
    assert "reconnectButton.setImageResource(R.drawable.ic_mbox_reconnect)" in row
    assert "root.addView(reconnectButton" not in ui
    assert "reconnectButton.setContentDescription" in row
    assert "guideVisible" in click
    assert "MBoxVpnService.paused()" in click
    assert "MBoxVpnService.ACTION_RECONNECT" in click
    assert "ACTION_STOP" not in click and "ACTION_START" not in click
    assert "setAction(ACTION_RECONNECT)" in service and '"USER_RECONNECT"' in service


def test_status_badge_setting_precedes_channel_creation():
    settings = (JAVA / "NotificationSettings.java").read_text()
    create = settings.split("static void ensureStatusChannel(", 1)[1].split("private static void ensureChannels", 1)[0]
    assert create.index("setShowBadge(false)") < create.index("createNotificationChannel(")
    assert "ensureStatusChannel(manager)" in (JAVA / "MBoxVpnService.java").read_text()
    assert "setShowBadge(false)" not in settings.split("static NotificationChannel alertChannel", 1)[1].split("return channel;", 1)[0]


def test_subscription_journal_keeps_credentials_and_responses_out():
    source = (JAVA / "SubscriptionStore.java").read_text()
    events = re.findall(r'MBoxEventLog\.event\((.*?)\);', source, re.S)
    assert events and all(any(tag in call for call in events)
                          for tag in ("SUB_ACTIVATE_POST", "SUB_HTTP_", "SUB_SAVED", "SUB_APPLIED"))
    for call in events:
        assert not re.search(r'\b(url|link|trimmed|scope|id|token|psk|clientId|getMessage|toString|getHost)\b', call)
