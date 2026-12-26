"""Keep the traffic shortcut, guide order and back navigation in sync."""
from pathlib import Path


def test_home_traffic_spotlight_and_navigation():
    path = 'android/app/src/main/java/io/mbox/android/MainActivity.java'
    src = (Path(__file__).resolve().parents[1] / path).read_text()
    home = src.split('View[] targets = {connectButton,', 1)[1].split('} else {', 1)[0]
    assert 'homeChooseProfileTarget, reconnectButton,' in home
    assert 'homeTrafficTarget, homeProfilesTarget, homeSettingsTarget' in home
    assert 'previewReconnect = guideVisible && guideStep == 3' in src
    assert 'previewReconnect || running ? View.VISIBLE : View.GONE' in src
    assert 'enabled = canReconnect && !guideVisible' in src
    assert 'reconnectButton.setEnabled(enabled)' in src
    assert 'reconnectButton.setAlpha(enabled || previewReconnect' in src
    assert home.count('UiLanguage.text(this,') == 7  # six descriptions and the heading
    assert 'server quota' in home and 'лимит на сервере' in home
    for token in ('LAST_HOME_FOCUS = 5;', 'guideFocus < LAST_HOME_FOCUS',
                  'guideFocus = LAST_HOME_FOCUS;', 'homeTrafficTarget = traffic;',
                  'animatePress(traffic);', 'trafficLayout.topMargin = dp(12);'):
        assert token in src


def test_guide_tracks_apk_replacements_and_defers_external_actions():
    path = 'android/app/src/main/java/io/mbox/android/MainActivity.java'
    src = (Path(__file__).resolve().parents[1] / path).read_text()
    offer, finish = src.split('private long packageUpdateTime()', 1)[1].split('private void finishGuide()', 1)
    assert 'lastUpdateTime' in offer and 'ProfileStore.hasProfile' not in offer
    assert 'Intent.ACTION_MAIN' in offer and 'intent.getData() != null' in offer
    assert 'guideVisible' in offer and 'update > 0' in offer
    assert 'getLong("seen_update", 0L) != update' in offer
    assert 'putLong("seen_update", update)' in finish.split('private void showGuide()', 1)[0]
    assert 'shouldOfferGuide(incoming)' in src and 'shouldOfferGuide(intent)' in src
    assert 'skip.setOnClickListener(v -> finishGuide())' in src
