"""Fail-safe evidence guards for HTTP 410 classification and profile-switch UI."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def test_switching_profile_is_not_a_sticky_stopped_message():
    src = (ROOT / 'android/app/src/main/java/io/mbox/android/MainActivity.java').read_text()
    assert 'uiMessage = "Switching VPN profile…";' not in src
    assert 'case SWITCHING:' in src
    assert 'status.setText(ui("Switching VPN profile…"));' in src
    assert 'uiMessage = "";' in src


def test_authenticated_session_410_has_bounded_diagnostic_classes():
    src = (ROOT / 'server/http_handlers.go').read_text()
    assert src.count('w.WriteHeader(http.StatusGone)') == 4
    for reason in ('up_plaintext_invalid', 'up_frame_parse', 'up_down_prepare', 'down_prepare'):
        assert src.count('log.Print("SESSION_FATAL reason=' + reason + '")') == 1
    assert 'log.Printf("SESSION_FATAL reason=%v"' not in src
    assert src.index('verifyHTTPControlMeta(s, r, "UP"') < src.index('SESSION_FATAL reason=up_frame_parse')
