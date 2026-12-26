"""Host-executable failover regression, plus Android VPN boundary checks."""
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "android/app/src/main/java/io/mbox/android"
SERVICE = JAVA / "MBoxVpnService.java"
QUIC = JAVA / "QuicLabTransport.java"
UI = JAVA / "MainActivity.java"


def test_mbd3_transport_policy_has_only_manual_modes():
    policy = (JAVA / "TransportPolicy.java").read_text()
    assert "enum Mode { AUTO, HTTPS, QUIC }" in policy
    assert "new TransportPolicy(" not in SERVICE.read_text()


def test_auto_transport_does_not_remove_vpn_or_bypass_https():
    src = SERVICE.read_text()
    assert src.index("ensureFailClosedVpnInterface();") < src.index("while (desiredRunning)")
    assert src.count("Process process = startCoreTransport();") == 1
    assert 'MBOX_MBD3_CARRIERS' in src
    assert 'MBOX_PROTOCOL' not in src
    assert 'MBOX_HTTP_BRIDGE_ADDR' not in src
    assert 'MBOX_QUIC_UNIX' not in src
    assert '"cronet".equals(httpStack)' in src
    assert 'cleanupAllTransport();' in src
    assert 'if (!desiredRunning)' in src


def test_auto_lab_preferences_are_legacy_only():
    quic = QUIC.read_text()
    ui = UI.read_text()
    assert "if (!AppRuntime.udpLabEnabled(c)) return false;" in quic
    assert "if (!configured(c)) return TransportPolicy.Mode.HTTPS;" in quic
    assert 'private static final String MODE = "mode-v1";' in quic
    assert 'cycleMode(' not in quic
    settings = (JAVA / 'TransportSettings.java').read_text()
    assert 'putString(MODE, selected.name())' in settings
    assert 'TransportPolicy.Mode.AUTO' in settings
    assert 'TransportPolicy.Mode.HTTPS' in settings
    assert 'TransportSettings.show(this,' in ui
    assert "TransportPolicy.Mode.QUIC" in quic
    assert 'getState() != MBoxVpnService.State.STOPPED' in ui
