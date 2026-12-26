"""Android UX/source safety checks; on-device behaviour still requires verification."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'
MAIN = (JAVA / 'MainActivity.java').read_text()
SERVICE = (JAVA / 'MBoxVpnService.java').read_text()
UPDATES = (JAVA / 'ReleaseUpdates.java').read_text()


def test_profiles_and_settings_are_separate_home_actions():
    settings = MAIN.split('private void showSettingsHome() {', 1)[1].split('private void showAdvancedSettings() {', 1)[0]
    profiles = MAIN.split('private void showProfileHub() {', 1)[1].split('private void showProfileExtras() {', 1)[0]
    assert 'profiles.setOnClickListener(v -> showProfileHub())' in MAIN
    assert 'settings.setOnClickListener(v -> showSettingsHome())' in MAIN
    assert 'this::importFromClipboard' in profiles and 'this::showImportDialog' in profiles
    assert 'this::importFromClipboard' not in settings and 'this::showImportDialog' not in settings
    assert 'this::showLanguagePage' in settings
    assert 'UpdatePanel.addBetaToggle(this, content)' in settings


def test_github_link_visible_on_home_and_release_check_direct_only():
    assert 'releases.setOnClickListener(v -> openGithubReleases())' in MAIN
    assert 'ReleaseUpdates.maybeCheck(this)' in MAIN
    assert 'UnderlyingNetworkMonitor.selectPreferredNetwork(' in UPDATES
    assert 'network.openConnection(new URL(url), Proxy.NO_PROXY)' in UPDATES
    assert 'MBoxVpnService.State.CONNECTED' not in UPDATES
    assert 'MBoxVpnService.updateLockdownEnabled()' in UPDATES
    assert '!networkUsable(c, network)' in UPDATES
    assert 'digest.matches(' in UPDATES
    assert 'bindProcessToNetwork(' not in UPDATES
    assert 'https://api.github.com/repos/RegSirius06/mbox/releases' in UPDATES
    assert 'https://github.com/RegSirius06/mbox/releases' in UPDATES
    assert 'setInstanceFollowRedirects(false)' in UPDATES
    assert 'MAX_BYTES = 1024 * 1024' in UPDATES
    assert 'INTERVAL_MS = 6 * 60 * 60 * 1000L' in UPDATES
    assert 'release.optBoolean("draft", true)' in UPDATES
    assert 'last_notified' not in UPDATES
    assert 'manager.notify(' not in UPDATES
    assert 'ReleaseUpdates.dismiss(this)' in MAIN
    assert 'UpdatePanel.addBetaToggle(this, content)' in MAIN
    assert 'updates.refresh()' in MAIN
    assert 'telegram.setOnClickListener' in MAIN


def test_home_version_footer_is_local():
    assert MAIN.index('root.addView(communityLinks,') < MAIN.index('UpdatePanel.addVersionFooter(this, root);')
    panel = (JAVA / 'UpdatePanel.java').read_text()
    footer = panel.split('static void addVersionFooter(', 1)[1].split('static void addBetaToggle(', 1)[0]
    assert 'ReleaseUpdates.current(a)' in footer
    assert 'ReleaseVersion.displayType(version)' in footer
    assert 'footer.setText(version + " (" + type + ")");' in footer
    assert 'maybeCheck(' not in footer and 'postDelayed(' not in footer
    assert 'setOnClickListener(' not in footer


def test_foreground_service_stop_action_on_both_notifications():
    assert 'private PendingIntent notificationStopIntent()' in SERVICE
    assert 'new Intent(this, MBoxVpnService.class).setAction(ACTION_STOP)' in SERVICE
    assert SERVICE.count('buildVpnNotification(text)') == 2
    assert 'notificationOpenIntent(), notificationStopIntent(), notificationReconnectIntent()' in SERVICE
    builder = (ROOT / 'android/app/src/main/java/io/mbox/android/VpnNotification.java').read_text()
    assert 'UiLanguage.text(context, "Disconnect"), stop)' in builder
    assert 'UiLanguage.text(context, "Reconnect", "Переподключиться"), reconnect)' in builder
    assert 'if (ACTION_STOP.equals(action))' in SERVICE
    assert 'private PendingIntent notificationOpenIntent()' in SERVICE
    assert 'Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP' in SERVICE
    action = SERVICE.split('if (ACTION_RECONNECT.equals(action))', 1)[1].split('if (ACTION_SWITCH_DIRECT.equals(action)', 1)[0]
    assert 'OsConstants.SIGUSR2' in action
    assert 'if (state == State.CONNECTED) return START_STICKY;' not in action
    assert 'return START_STICKY;' in action.split('OsConstants.SIGUSR2', 1)[1].split('catch', 1)[0]
    assert 'requestStop()' not in action and 'process.destroy()' not in action
    recovery = (ROOT / 'client/mbd3_recovery.go').read_text()
    assert 'inner.forceReconnect.Swap(false)' in recovery
    assert 'inner.forceReconnect.Store(false)' in recovery
