"""Keep the traffic shortcut, guide order and back navigation in sync."""
from pathlib import Path


def test_home_traffic_spotlight_and_navigation():
    path = 'android/app/src/main/java/io/mbox/android/MainActivity.java'
    src = (Path(__file__).resolve().parents[1] / path).read_text()
    home = src.split('View[] targets = {connectButton,', 1)[1].split('} else {', 1)[0]
    assert 'homeTrafficTarget' in home
    assert home.count('UiLanguage.text(this,') == 6  # five descriptions and the heading
    assert 'server quota' in home and 'лимит на сервере' in home
    for token in ('LAST_HOME_FOCUS = 4;', 'guideFocus < LAST_HOME_FOCUS',
                  'guideFocus = LAST_HOME_FOCUS;', 'homeTrafficTarget = traffic;',
                  'animatePress(traffic);', 'trafficLayout.topMargin = dp(12);'):
        assert token in src
