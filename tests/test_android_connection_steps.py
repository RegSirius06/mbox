"""Exercise the actual bounded UI timeline without an Android device."""
from pathlib import Path
import subprocess

JAVA = Path(__file__).resolve().parents[1] / "android/app/src/main/java/io/mbox/android"


def test_connection_steps(tmp_path):
    harness = tmp_path / "Steps.java"
    harness.write_text('''package io.mbox.android;
class MBoxVpnService {
    enum State { CONNECTING, VERIFYING, RECOVERING, CONNECTED }
}
public class Steps {
    static int changes;
    public static void main(String[] args) {
        ConnectionSteps.changed = () -> changes++;
        ConnectionSteps.reset();
        assert ConnectionSteps.latest(true, "fallback").equals("fallback");
        ConnectionSteps.record("Checking imported MBox profile…", 1000);
        ConnectionSteps.record("Checking imported MBox profile…", 1001);
        ConnectionSteps.transport("QUIC_HANDSHAKE_SECOND_SOCKET", MBoxVpnService.State.CONNECTING, 1100);
        ConnectionSteps.transport("MBD3_OPEN_OK_QUIC", MBoxVpnService.State.VERIFYING, 1190);
        ConnectionSteps.record("Encrypted remote session verified via QUIC", 1230);
        ConnectionSteps.transport("MBD3_OPEN_FAILED_HTTPS", MBoxVpnService.State.CONNECTED, 1231);
        ConnectionSteps.record("VPN failed closed: PRIVATE", 1232);
        ConnectionSteps.record("MBD3_OPEN_OK_PRIVATE_QUIC", 1233);
        assert changes == 4;
        ConnectionSteps[] rows = ConnectionSteps.history();
        assert rows.length == 4;
        assert rows[0].label(true).equals("Проверка профиля") && rows[0].time(true).equals("0 мс");
        assert rows[1].label(true).equals("QUIC · второй сокет") && rows[1].elapsed == 100;
        assert rows[1].result == ConnectionSteps.Result.STEP;
        assert rows[2].label(true).equals("QUIC · сессия открыта") && rows[2].time(true).equals("190 мс");
        assert rows[3].label(true).equals("Подключено через QUIC") && rows[3].time(true).equals("230 мс");
        assert rows[3].result == ConnectionSteps.Result.OK;
        for (ConnectionSteps row : rows) {
            assert !row.label(true).contains("PRIVATE") && !row.time(true).contains("+");
        }
        assert ConnectionSteps.latest(false, "").equals("Connected via QUIC");
        assert rows[0].label(false).equals("Checking profile");
        for (int i = 0; i < 80; i++)
            ConnectionSteps.transport(i % 2 == 0 ? "MBD3_RESUME_FAILED_QUIC" : "MBD3_OPEN_OK_HTTPS",
                    MBoxVpnService.State.RECOVERING, 2000 + i);
        rows = ConnectionSteps.history();
        assert rows.length == 32 && rows[0].elapsed == 1048;
        assert rows[0].time(true).equals("1,04 с") && rows[0].result == ConnectionSteps.Result.ERROR;
        assert rows[31].time(false).equals("1.07 s") && rows[31].result == ConnectionSteps.Result.OK;
        assert ConnectionSteps.latest(true, "").equals("HTTPS · сессия открыта");
        ConnectionSteps.reset();
        assert ConnectionSteps.history().length == 0;
        ConnectionSteps.record("Checking imported MBox profile…", 5000);
        ConnectionSteps.record("ACCOUNT_LIMIT", 67000);
        assert ConnectionSteps.history()[1].time(true).equals("1 мин 2 с");
        assert ConnectionSteps.history()[1].result == ConnectionSteps.Result.ERROR;
        assert ConnectionSteps.latest(true, "").equals("Доступ ограничен");
        for (String code : new String[]{"404_QUIC", "502_HTTPS"}) {
            ConnectionSteps.transport("MBD3_PREFLIGHT_HTTP_" + code, MBoxVpnService.State.RECOVERING, 68000);
            assert ConnectionSteps.latest(true, "").contains("HTTP " + code.substring(0, 3));
            assert ConnectionSteps.latest(false, "").contains(code.substring(4));
        }
    }
}''')
    subprocess.run(["javac", "--release", "17", "-d", str(tmp_path),
                    str(JAVA / "ConnectionSteps.java"), str(harness)], check=True)
    subprocess.run(["java", "-ea", "-cp", str(tmp_path), "io.mbox.android.Steps"], check=True)


def test_progress_wiring():
    actions = (JAVA / "ProfileActions.java").read_text()
    service = (JAVA / "MBoxVpnService.java").read_text()
    activity = (JAVA / "MainActivity.java").read_text()
    assert "ConnectionSteps.record(next," in service and "ConnectionSteps.reset()" in service
    assert "ConnectionSteps.transport(event," in service and "process == mbox && desiredRunning" in service
    details = (JAVA / "ConnectionDetails.java").read_text()
    assert "ConnectionSteps.history()" in details and "status.setText(lines)" in actions
    assert "ConnectionDetails.show(a, status)" in actions and "status.getTag()" in details
    assert "events.length - 1; i >= 0" in details and "removeCallbacks(update)" in details
    assert "if (seconds > 0) detail =" in actions
    assert "handler.removeCallbacks(phaseUpdate)" in activity and "ConnectionSteps.changed = null" in activity
