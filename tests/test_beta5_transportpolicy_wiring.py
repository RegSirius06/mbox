"""Regression: production MBoxVpnService must use the real TransportPolicy constructor.

The host Java policy tests previously compiled only TransportPolicy, not MBoxVpnService.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICE = (ROOT / "android/app/src/main/java/io/mbox/android/MBoxVpnService.java").read_text()
POLICY = (ROOT / "android/app/src/main/java/io/mbox/android/TransportPolicy.java").read_text()


def test_service_uses_only_mbd3_carriers():
    assert "enum Mode { AUTO, HTTPS, QUIC }" in POLICY
    assert "new TransportPolicy(" not in SERVICE
    assert SERVICE.count("Process process = startCoreTransport();") == 1
    assert "private static long jitteredReconnectDelay(long base)" in SERVICE
