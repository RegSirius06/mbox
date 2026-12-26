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


def test_retry_states_share_the_profile_row_and_status_height():
    ui = (JAVA / "MainActivity.java").read_text().split("void refreshUi()", 1)[1]
    running = ui.split("boolean running =", 1)[1].split(";", 1)[0]
    for state in ("CONNECTING", "VERIFYING", "RECOVERING", "CONNECTED", "DISCONNECTED"):
        assert "State." + state in running
    assert "previewReconnect || running ? View.VISIBLE : View.GONE" in ui
    assert "ProfileActions.prepareStatus(status, vpnState)" in ui
    row = (JAVA / "ProfileActions.java").read_text()
    assert "fixedText(status, 2)" in row and "fixedText(summary, 2)" in row
    assert "fixedText(profile, 1)" in row and "fixedText(provider, 1)" in row
    assert "field.setLines(count)" in row and "field.setLayoutParams(new LinearLayout.LayoutParams(-1, height))" in row
    prepare = row.split("static void prepareStatus(", 1)[1].split("static void failed(", 1)[0]
    assert "setLayoutParams" not in prepare and "setMaxLines" not in prepare
    assert "MBoxVpnService.retrySeconds()" in row and "status.setTag(QuotaRetry.details(" in row
    assert "ProfileActions.failed(this, status" in ui and "Integer.MAX_VALUE" not in row
    assert "v.postDelayed(() -> v.setEnabled(true)" not in ui


def test_network_change_interrupts_both_startup_waits():
    service = (JAVA / "MBoxVpnService.java").read_text()
    assert service.index("openingGeneration = attemptNetworkGeneration") < service.index("Process process = startCoreTransport()")
    waits = service.split("private void waitForCore(", 1)[1].split("private void requestStop(", 1)[0]
    assert waits.count("awaitStartup(process,") == 2
    assert waits.index("openingGeneration != underlyingChangeGeneration.get()") < waits.index("ready.await(")
    stale = service.split('"STARTUP_NETWORK_CHANGED"', 1)[1].split("continue;", 1)[0]
    assert "cleanupCoreTransport()" in stale and "cleanupAllTransport()" not in stale
    assert "reconnectDelay = RECONNECT_MIN_MS" in stale
