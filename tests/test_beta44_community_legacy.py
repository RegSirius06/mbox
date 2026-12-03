from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def test_telegram_is_next_to_github_in_home_footer():
    main = (ROOT / "android/app/src/main/java/io/mbox/android/MainActivity.java").read_text()
    footer = main.split("LinearLayout communityLinks = new LinearLayout(this);", 1)[1].split("} else {", 1)[0]
    assert '"Telegram · Community"' in footer
    assert '"GitHub · Releases"' in footer
    assert 'openExternalPage("https://t.me/github_mailbox")' in footer
    settings = main.split("private void showSettingsHome()", 1)[1].split("private void showProfileHub()", 1)[0]
    assert 'addPageAction(content, "Telegram community"' not in settings


def test_beta5_installer_no_longer_offers_legacy_modes():
    install = (ROOT / "install.sh").read_text()
    assert 'mboxctl sync >/dev/null' in install
    assert 'LEGACY_IDS_MODE' not in install
    assert 'LEGACY_EMPTY_MODE' not in install
    assert 'LEGACY_CONTROL_MODE' not in install


def test_beta5_open_is_canonical_and_control_is_authenticated():
    ctl = (ROOT / "tools/mboxctl/mboxctl.py").read_text()
    assert '"require_authenticated_control": "true"' in ctl
    assert '"accept_legacy_client_ids": "true"' not in ctl
    server = (ROOT / "server/crypto.go").read_text()
    assert 'parseNoiseRoutePayload(payload)' in server
    assert '[]byte("MBD3")' in server
    assert '[]byte("MBD2")' not in server
    assert '[]byte("MBD1")' not in server
