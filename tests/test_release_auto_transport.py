"""Production safe selection is separate from developer-only lab switches."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT / "android/app/src/main/java/io/mbox/android"


def test_transport_is_public_without_udp_probe():
    ui = (ANDROID / "MainActivity.java").read_text()
    diagnostics = (ROOT / 'android/app/src/main/java/io/mbox/android/MainActivity.java').read_text()
    public_settings = ui.split('private void showSettingsHome() {', 1)[1].split('private void showProfileHub()', 1)[0]
    assert 'TransportSettings.show(this,' in diagnostics
    assert 'if (AppRuntime.udpLabEnabled(a))' not in diagnostics
    assert 'runUdpProbe' not in diagnostics
    assert 'this::runUdpProbe' not in public_settings
    assert 'TransportSettings.show(' in public_settings
    assert 'showLabTools' not in ui
    assert 'showTransportDialog()' not in ui


def test_release_overrides_stale_manual_preferences():
    source = (ANDROID / "QuicLabTransport.java").read_text()
    part = source.split('static TransportPolicy.Mode mode(Context c) {', 1)[1].split('static TransportPolicy.Mode cycleMode', 1)[0]
    assert 'if (!configured(c)) return TransportPolicy.Mode.HTTPS;' in part
    assert 'if (!AppRuntime.udpLabEnabled(c)) return TransportPolicy.Mode.AUTO;' in part
    assert part.index('TransportSettings.mode(c)') < part.index('if (!AppRuntime.udpLabEnabled(c))')
    assert 'if (explicit == TransportPolicy.Mode.QUIC || explicit == TransportPolicy.Mode.HTTPS) return explicit;' in part
    assert part.index('if (!AppRuntime.udpLabEnabled(c))') < part.index('prefs.getString(MODE, null)')
    assert 'cycleMode(' not in source
    assert 'putString(MODE' not in source


def test_production_settings_are_visible_and_do_not_enable_lab():
    ui = (ANDROID / "MainActivity.java").read_text()
    diagnostics = (ROOT / 'android/app/src/main/java/io/mbox/android/MainActivity.java').read_text()
    assert 'TransportSettings.show(this,' in diagnostics
    assert 'runUdpProbe' not in diagnostics and 'showDiagnostics' not in ui
    settings = (ANDROID / "TransportSettings.java").read_text()
    assert '"mbox-transport-settings"' in settings and '"mode-v2"' in settings
    assert 'Applies at next connection' in settings and 'if (!stopped(a))' not in settings
    assert 'enable_udp_lab' not in settings and 'MBOX_DEVELOPER_MODE' not in settings


def test_vpn_service_observes_effective_mode():
    service = (ANDROID / "MBoxVpnService.java").read_text()
    assert 'selectedPolicy = TransportSettings.mode(this)' in service
    assert 'networkDebug, selectedPolicy, TransportSettings.mbd3Failback(this)' in service
    runtime = (ANDROID / "AppRuntime.java").read_text()
    assert 'ApplicationInfo.FLAG_DEBUGGABLE' in runtime


def test_production_reads_mode_v2_but_ignores_private_udp_and_failback_overrides():
    settings = (ANDROID / "TransportSettings.java").read_text()
    assert 'DiagnosticsPage' not in settings
    assert 'Mode.valueOf(value)' in settings
    assert 'return TransportPolicy.Mode.AUTO;' in settings
    assert 'prefs(c).getString(MODE, null)' in settings
    assert 'return UdpMode.AUTO;' in settings and 'getString(UDP_MODE' not in settings
    assert 'mbd3Failback(Context c) { return true; }' in settings
    assert 'selected == TransportPolicy.Mode.QUIC && !QuicLabTransport.configured(a)' in settings
    assert 'button.setEnabled(false)' in settings
