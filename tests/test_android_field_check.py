import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "tools/mbox-android-check.py"
tool = runpy.run_path(str(SCRIPT))


def event(t, seq, name):
    return f"2026-01-01T00:00:00Z mono_ms={t} seq={seq} source=CORE event={name}"


def test_suspend_across_fallback_and_private_input(tmp_path):
    rows = [(0, "VPN_START"), (1, "MBD3_ACCOUNT_LIMIT"), (2, "VPN_START"),
            (10, "MBD3_PATH_VERIFIED_QUIC_GEN_1"), (200, "SCREEN_OFF"),
            (40200, "SCREEN_ON"), (40210, "MBD3_WAKE_AGE_MS_40200_SLEEP_MS_39000"),
            (41710, "MBD3_CARRIER_LOST"), (42020, "MBD3_PREFLIGHT_HTTP_502_QUIC"),
            (42700, "MBD3_RESUME_OK_HTTPS"), (42999, "MBD3_CARRIER_RESUMED"),
            (43010, "MBD3_WAKE_VERIFIED_MS_2800"), (43012, "MBD3_PATH_VERIFIED_HTTPS_GEN_2"),
            (43050, "MBD3_PRIVATE_VALUE")]
    raw = "Model=PRIVATE\nMaintenance=Active\n" + "\r\n".join(event(t, i, name) for i, (t, name) in enumerate(rows))
    src, dest = tmp_path / "с пробелом.txt", tmp_path / "result.json"
    src.write_text(raw, encoding="utf-8-sig")
    command = [sys.executable, str(SCRIPT), "--events", str(src), "--out", str(dest)]
    subprocess.run(command, check=True)
    data = json.loads(dest.read_text())
    assert "PRIVATE" not in str(data) and "MBD3_ACCOUNT_LIMIT" not in data["counts"]
    assert data["snapshot"] == {"Maintenance": "Active"}
    wake, = data["wakes"]
    assert (wake["screen_off_ms"], wake["suspend_ms"], wake["loss_ms"]) == (40000, 39000, 1510)
    assert wake["verified_ms"] == 2810 and data["wake_summary"]["max_ms"] == 2800
    assert data["recoveries"][0]["to"] == "HTTPS"
    assert data["recoveries"][0]["verified_ms"] == 1302
    assert subprocess.run(command, capture_output=True).returncode != 0
    assert json.loads(dest.read_text()) == data


def test_process_reset_gaps_and_unrelated_heartbeat():
    rows = [(1, 1, "SCREEN_ON"), (2, 2, "MBD3_WAKE_AGE_MS_100_SLEEP_MS_2"),
            (3, 4, "MBD3_WAKE_VERIFIED_MS_1 dropped=1"),
            (4, 5, "MBD3_CARRIER_LOST"), (5, 6, "CORE_STARTED_MBD3"),
            (6, 7, "MBD3_PATH_VERIFIED_QUIC_GEN_2"), (0, 1, "SCREEN_ON"),
            (50, 2, "MBD3_PATH_VERIFIED_QUIC_GEN_1")]
    d = tool["analyze"]("\n".join(event(*r) for r in rows))
    assert d["resets"] == d["gaps"] == d["dropped"] == 1
    assert d["recoveries"][0]["verified_ms"] is None
    assert d["wake_summary"]["unconfirmed_probes"] == 1
    assert d["wake_summary"]["max_ms"] is None
    assert d["wakes"][-1]["proof"] == "next_path_event"
    with pytest.raises(ValueError):
        tool["analyze"]("private")


def test_doze_exit_precedes_screen_on():
    events = ["SCREEN_OFF", "MBD3_WAKE_AGE_MS_90000_SLEEP_MS_60000", "SCREEN_ON",
              "MBD3_WAKE_VERIFIED_MS_80", "MBD3_PLANNED_SWITCH", "MBD3_CARRIER_LOST"]
    d = tool["analyze"]("\n".join(event(i * 40, i, name) for i, name in enumerate(events)))
    assert len(d["wakes"]) == 1 and d["wake_summary"]["max_ms"] == 80
    assert d["recoveries"][0]["planned"]


def test_ui_no_raw_text_and_foreign_buttons():
    xml = '''<hierarchy>
    <node package="io.mbox.android" class="android.widget.TextView" clickable="true" text="Доступ ограничен&#10;PRIVATE"/>
    <node package="io.mbox.android" class="android.widget.Button" enabled="true" text="Стоп"/>
    <node package="io.mbox.android" enabled="false" content-desc="Reconnect"/>
    <node package="other" class="android.widget.Button" enabled="true" text="Check access"/>
    </hierarchy>'''
    assert tool["card"](xml) == dict(state="RESTRICTED", stop=True, check_access=False, reconnect=False)


def test_usb_wrong_build_stops_before_sampling(monkeypatch, tmp_path):
    def fake(*args):
        if args == ("get-state",):
            return "device"
        if args[1] == "pm":
            return "package:/data/app/test/base.apk"
        assert args[1] == "sha256sum"
        return "a" * 64
    monkeypatch.setitem(tool["observe"].__globals__, "adb", fake)
    apk = tmp_path / "fixture.apk"
    apk.write_bytes(b"wrong")
    with pytest.raises(ValueError, match="differs"):
        tool["observe"](apk, 0, True)
