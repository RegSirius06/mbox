"""Replay a denied preflight through the same parser as the VPN service."""
from pathlib import Path
import subprocess

JAVA = Path(__file__).resolve().parents[1] / "android/app/src/main/java/io/mbox/android"


def test_repeated_preflight(tmp_path):
    (tmp_path / "Context.java").write_text("package android.content; public class Context {}")
    (tmp_path / "Replay.java").write_text("""
package io.mbox.android;
import android.content.Context;
class SubscriptionStore {
    static boolean traffic;
    static String active="a", refused="";
    static boolean quotaBlocked(Context c) { return traffic; }
    static String quotaMessage(Context c) { return "confirmed"; }
    static String activeId(Context c) {return active;}
    static boolean accountBlocked(Context c) {return !active.isEmpty() && active.equals(refused);}
    static void rememberLimit(Context c, String id) {if(id.equals(active)) refused=id;}
}
class UiLanguage { static String text(Context c, String en, String ru) { return en; } }
class Replay {
    static Mbd3EventDiagnostics parser(QuotaRetry retry) {
        return new Mbd3EventDiagnostics(e -> retry.observe(null, "a", e));
    }
    public static void main(String[] args) {
        QuotaRetry retry = new QuotaRetry();
        Mbd3EventDiagnostics p = parser(retry);
        p.accept("NET stage=MBD3 code=PREFLIGHT_FAILED_HTTPS",1120);
        p.accept("NET stage=MBD3 code=OPEN_OK_QUIC",1140);
        retry.connected();
        assert retry.reason(null)==null;
        for (int i=0;i<10;i++) retry.startFailed();
        assert retry.reason(null)==null; // ordinary recovery of a previously working VPN
        p.accept("STREAM 2 server error: global stream quota exceeded",104000);
        p.accept("STREAM 3 server error: account limit added",104001);
        p.accept("STREAM 0 server error: account limit",104002);
        p.accept("unexpected STREAM 1 server error: account limit",104003);
        assert !retry.limited() && retry.reason(null)==null;
        p.accept("2026/12/26 01:34:28 STREAM 3 server error: account limit",104100);
        assert retry.limited() && retry.reason(null).contains("restricted");
        retry.networkChanged();
        assert !retry.connected(); // late success cannot publish CONNECTED
        assert retry.limited();
        for (int i=0;i<100;i++) {
            retry.networkChanged();
            p.accept("NET stage=MBD3 code=OPEN_OK_HTTPS",104101+i);
            assert !retry.connected() && retry.reason(null).contains("restricted");
        }
        retry.reset();
        assert retry.reason(null).contains("restricted");
        retry=new QuotaRetry();
        assert retry.reason(null).contains("restricted"); // Stop, new service, Connect
        assert QuotaRetry.details(null,retry.reason(null),true).contains("Check access");
        SubscriptionStore.active="b";
        parser(retry).accept("STREAM 4 server error: account limit",105000);
        assert !retry.limited(); // the previous profile's process finished late
        assert retry.reason(null)==null;
        SubscriptionStore.active="a";
        SubscriptionStore.traffic=true;
        assert retry.reason(null).equals("confirmed");
        SubscriptionStore.traffic=false;
        SubscriptionStore.refused="";
        assert retry.reason(null)==null;
        for (int run=0;run<2;run++) {
            retry.reset();
            if(run==1) retry.connected();
            for(int i=0;i<3;i++) {
                p=parser(retry);
                p.accept("NET stage=MBD3 code=PREFLIGHT_HTTP_404_QUIC",50000L*i);
                p.accept("NET stage=MBD3 code=PREFLIGHT_HTTP_404_HTTPS",50000L*i+4);
                p.accept("NET stage=MBD3 code=PREFLIGHT_EXCHANGE_HTTPS",50000L*i+50);
                p.accept("NET stage=MBD3 code=PREFLIGHT_DEADLINE",50000L*i+75);
                assert retry.reason(null)==null;
                retry.startFailed();
            }
            assert retry.exhausted() && retry.reason(null).contains("Three");
            assert !SubscriptionStore.accountBlocked(null);
        }
        retry.reset();
        retry.startFailed();retry.startFailed();
        assert retry.reason(null)==null;
        retry.startFailed();
        assert retry.exhausted();
        retry.reset();
        retry.startFailed();retry.startFailed();
        retry.connected();
        assert retry.reason(null)==null;
    }
}
""")
    subprocess.run(["javac", "--release", "17", "-d", str(tmp_path),
                    *map(str, tmp_path.glob("*.java")), str(JAVA / "QuotaRetry.java"),
                    str(JAVA / "Mbd3EventDiagnostics.java")], check=True)
    subprocess.run(["java", "-ea", "-cp", str(tmp_path), "io.mbox.android.Replay"], check=True)


def test_quota_wiring():
    service = (JAVA / "MBoxVpnService.java").read_text()
    store = (JAVA / "SubscriptionStore.java").read_text()
    assert 'state != State.CONNECTED || "MBD3_ACCOUNT_LIMIT".equals(event)' in service
    assert 'if (quotaRetry.limited()) { cleanupCoreTransport(); continue; }' in service
    assert "quotaRetry.observe(this, owner, event)" in service
    assert "quotaRetry.startFailed()" in service and "quotaRetry.connected()" in service
    assert "SubscriptionStore.needsAccessCheck(this)" in service
    assert "rememberLimit(Context c, String id)" in store
    assert "hasTrafficCap" not in (JAVA / "QuotaRetry.java").read_text()
    assert "if (accountBlocked(c)) return new Denied" in store
    assert "quotaRetry.reason(this)" in service and "SUB_RETRY_PAUSED" in service
    assert "if (quotaBlocked(c)) return new Denied" in store
    assert 'case "traffic_limit": trafficLimit=true;' in store
    assert "remove(quotaKey(id))" in store
    assert "process == mbox && !quotaRetry.limited()" in service
    assert "if (!quotaRetry.connected()) return;" in service
    assert "process != mbox || process == retiringCore || !desiredRunning || switching.get()" in service
    assert "!quotaRetry.limited() && (holdTun || ProfileActions.canReconnect(state))" in service
    assert "if (!canReconnect()) return null;" in service
    assert "if (!canReconnect()) return START_STICKY;" in service
    assert "if (reconnect != null)" in (JAVA / "VpnNotification.java").read_text()
