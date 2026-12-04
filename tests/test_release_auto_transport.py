"""Production safe selection is separate from developer-only lab switches."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT / "android/app/src/main/java/io/mbox/android"


def test_udp_probe_is_debug_only_and_manual_transport_stays_in_diagnostics():
    ui = (ANDROID / "MainActivity.java").read_text()
    diagnostics = (ROOT / 'android/app/src/diagnostics/java/io/mbox/android/DiagnosticsPage.java').read_text().split('void show() {', 1)[1].split('private void showRecoveryGraceDialog()', 1)[0]
    public_settings = ui.split('private void showSettingsHome() {', 1)[1].split('private void showProfileHub()', 1)[0]
    assert 'TransportSettings.show(a)' in diagnostics
    assert 'if (AppRuntime.udpLabEnabled(a))' not in diagnostics
    assert 'a::runUdpProbe' in diagnostics
    assert 'this::runUdpProbe' not in public_settings
    assert 'TransportSettings.show(' not in public_settings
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
    cycle = source.split('static TransportPolicy.Mode cycleMode(Context c) {', 1)[1]
    assert 'if (!AppRuntime.udpLabEnabled(c)) {' in cycle
    assert 'throw new SecurityException("Manual transport mode requires debug build")' in cycle


def test_production_settings_are_hidden_and_do_not_enable_lab():
    ui = (ANDROID / "MainActivity.java").read_text()
    diagnostics = (ROOT / 'android/app/src/diagnostics/java/io/mbox/android/DiagnosticsPage.java').read_text().split('void show() {', 1)[1].split('private void showRecoveryGraceDialog()', 1)[0]
    assert 'TransportSettings.show(a)' in diagnostics
    assert diagnostics.index('TransportSettings.show(a)') < diagnostics.index('a::runUdpProbe')
    settings = (ANDROID / "TransportSettings.java").read_text()
    assert '"mbox-transport-settings"' in settings and '"mode-v2"' in settings
    assert 'State.STOPPED' in settings and 'if (!stopped(a))' in settings
    assert 'enable_udp_lab' not in settings and 'MBOX_DEVELOPER_MODE' not in settings


def test_vpn_service_observes_effective_mode():
    service = (ANDROID / "MBoxVpnService.java").read_text()
    assert 'QuicLabTransport.mode(this)' in service
    runtime = (ANDROID / "AppRuntime.java").read_text()
    assert 'ApplicationInfo.FLAG_DEBUGGABLE' in runtime


def test_production_ignores_saved_diagnostics_transport_preferences():
    settings = (ANDROID / "TransportSettings.java").read_text()
    mode = settings.split('static TransportPolicy.Mode mode(Context c) {', 1)[1].split('static void setMode', 1)[0]
    udp = settings.split('static UdpMode udpMode(Context c) {', 1)[1].split('// Capability and user selection', 1)[0]
    failback = settings.split('static boolean mbd3Failback(Context c) {', 1)[1].split('\n    }', 1)[0]

    assert 'if (!DiagnosticsPage.ENABLED) return TransportPolicy.Mode.AUTO;' in mode
    assert 'if (!DiagnosticsPage.ENABLED) return UdpMode.AUTO;' in udp
    assert 'return !DiagnosticsPage.ENABLED || prefs(c).getBoolean(FAILBACK, true);' in failback

    normal = (ROOT / 'android/app/src/noDiagnostics/java/io/mbox/android/DiagnosticsPage.java').read_text()
    diagnostics = (ROOT / 'android/app/src/diagnostics/java/io/mbox/android/DiagnosticsPage.java').read_text()
    assert 'static final boolean ENABLED = false;' in normal
    assert 'static final boolean ENABLED = true;' in diagnostics
