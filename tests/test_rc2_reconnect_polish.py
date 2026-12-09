from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "android/app/src/main/java/io/mbox/android"


def test_reconnect_request_has_one_owner():
    recovery = (ROOT / "client/mbd3_recovery.go").read_text()
    assert "finish := inner.bindReconnectCancel(cancel)" in recovery
    assert "inner.healthProbeCarrierContext(attempt, budget, next.done)" in recovery
    assert "t.requestReconnect()" in (ROOT / "client/main.go").read_text()
    assert "MANUAL_RECONNECT_RETRY" in recovery
    service = (JAVA / "MBoxVpnService.java").read_text()
    assert 'MBoxEventLog.event(this, "RECONNECT_BUTTON_REQUESTED")' in service
    assert 'MBoxEventLog.event(this, "RECONNECT_SIGNAL_SENT")' in service
    assert 'line.endsWith("NET stage=MBD3 code=MANUAL_RECONNECT")' in service
    assert "AUTO_WINDOW_MS = 600_000L" in (JAVA / "MaintenanceAdvice.java").read_text()
