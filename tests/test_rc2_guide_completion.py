"""Guide coverage and read-only previews; visual acceptance is on-device."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACTIVITY = ROOT / "android/app/src/main/java/io/mbox/android/MainActivity.java"


def test_guide_picker_uses_inert_examples_without_network_or_profile_selection():
    src = ACTIVITY.read_text()
    demo = src.split("private void showGuidePicker(boolean measured)", 1)[1].split("private void showProfilePickerPage(", 1)[0]
    assert 'showGuidePicker(guideFocus == 1)' in src
    assert 'showProfilePickerPage(' in demo
    assert 'ProfilePickerLabels.SELECTED' in demo
    assert 'Example subscription' in demo and 'Example' in demo
    assert 'Measure QUIC / HTTPS' in demo and 'QUIC 42 ms' in demo
    assert 'Arrays.asList(inert, inert, inert)' in demo
    assert 'ProfileLatency.measure(' not in demo
    assert 'selectSubscriptionProfile(' not in demo
    assert 'selectDirectProfile(' not in demo
    assert 'importButton.setOnClickListener(v -> { if (!guideVisible) showImportDialog(); });' in src


def test_guide_visits_real_notification_settings_and_preserves_return_navigation():
    src = ACTIVITY.read_text()
    guide = src.split('private void renderGuide()', 1)[1].split('private void guideNext()', 1)[0]
    assert 'guideFocus == 6 ? settingsMaintenanceTarget : settingsNotificationsTarget' in guide
    assert 'else if (guideFocus == 8)' in guide
    assert 'NotificationSettings.show(this)' in guide
    assert 'NotificationSettings.addGuideAction(this, card)' in src
    assert 'guideFocus < 8' in src and 'boolean last = guideStep == 4 && guideFocus == 8;' in src
    assert 'guideFocus - 2' in guide
    assert 'guideStep == step && guideFocus == position' in guide
    assert 'guideOverlay.getParent() != null' in src
    assert 'if (guideVisible) renderGuide(); else showSettingsHome();' in src



def test_notification_guide_button_uses_existing_style():
    helper = (ACTIVITY.parent / 'NotificationSettings.java').read_text()
    action = helper.split('static void addGuideAction', 1)[1].split('private static void openSettings', 1)[0]
    assert 'a.guideActionButton(' in action
    assert 'new Button(' not in action
    assert 'Button guideActionButton(String label, boolean primary)' in ACTIVITY.read_text()


def test_reselecting_mode_keeps_pending_advice_and_mode_changes_cancel_before_publish():
    settings = (ACTIVITY.parent / 'StabilitySettings.java').read_text()
    setter = settings.split('static void set(Activity a, boolean enabled, Runnable done)', 1)[1].split('static void choose', 1)[0]
    assert 'if (active(a) != enabled) cancelOffer(a);' in setter
    assert setter.index('cancelOffer(a)') < setter.index('.putBoolean("active", enabled)')
    assert setter.count('cancelOffer(a)') == 1
    assert 'done.run();' in setter
