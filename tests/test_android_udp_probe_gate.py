"""Both builds must omit STUN and keep local accounting off physical sockets."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT / "android/app/src/main/java/io/mbox/android"


def test_no_stun_egress_in_either_build():
    assert not list(ANDROID.parents[4].rglob("UdpLabProbe.java"))
    for source in ANDROID.parents[4].rglob("*.java"):
        text=source.read_text()
        assert "STUN_IPV4" not in text and "74, 125, (byte) 250, (byte) 129" not in text
        assert "runUdpProbe(" not in text
    for target in ("TrafficBridge","PacketMeter"):
        text=(ANDROID / (target+".java")).read_text()
        for forbidden in ("openConnection(", "getAllByName(", "bindProcessToNetwork(", ".protect(", "DatagramSocket("):
            assert forbidden not in text
    bridge=(ANDROID / "TrafficBridge.java").read_text()
    assert "Os.socketpair(OsConstants.AF_UNIX" in bridge
    assert "cm.getConnectionOwnerUid(" in bridge
