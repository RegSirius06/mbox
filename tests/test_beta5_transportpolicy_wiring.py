"""Regression: production MBoxVpnService must use the real TransportPolicy constructor.

The host Java policy tests previously compiled only TransportPolicy, not MBoxVpnService.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICE = (ROOT / "android/app/src/main/java/io/mbox/android/MBoxVpnService.java").read_text()
POLICY = (ROOT / "android/app/src/main/java/io/mbox/android/TransportPolicy.java").read_text()


def test_service_calls_existing_policy_constructor():
    assert "final class TransportPolicy {" in POLICY
    assert "TransportPolicy(" not in POLICY  # Java supplies a no-arg constructor.
    assert SERVICE.count("new TransportPolicy()") == 1
    assert "new TransportPolicy(MBoxVpnService::jitteredReconnectDelay)" not in SERVICE
    assert "private static long jitteredReconnectDelay(long base)" in SERVICE
