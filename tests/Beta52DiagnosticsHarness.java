package io.mbox.android;

import java.util.ArrayList;
import java.util.List;

public class Beta52DiagnosticsHarness {
    static void check(boolean ok) { if (!ok) throw new AssertionError("diagnostic contract"); }
    public static void main(String[] args) {
        List<String> events = new ArrayList<>();
        Mbd3EventDiagnostics d = new Mbd3EventDiagnostics(events::add);
        String p = "2026/12/01 23:00:00 NET stage=MBD3 code=";
        d.accept(p+"APTCP_BOUND", 1);
        d.accept(p+"APTCP_BOUND", 2);
        d.verified("QUIC", 1);
        d.verified("QUIC", 1);
        d.accept(p+"CARRIER_LOST", 1000);
        d.accept(p+"CARRIER_LOST", 2000);
        d.accept(p+"RECOVERY_WINDOW index=1", 2001);
        d.accept(p+"RECOVERY_PAUSE seconds=10", 3000);
        d.accept(p+"CARRIER_RESUMED", 4500);
        d.verified("HTTPS", 2);
        d.verified("HTTPS", 2);
        d.accept(p+"CARRIER_LOST", 5000);
        d.accept(p+"CARRIER_RESUMED", 6000);
        d.verified("HTTPS", 2); // same gateway; new carrier still recorded
        d.accept(p+"CARRIER_LOST", 7000);
        d.ended(7100);
        d.accept(p+"RECOVERY_WINDOW index=6", 7101);
        d.accept(p+"APTCP_BOUND extra_secret", 7101);
        d.verified("secret", 3);
        check(events.equals(List.of("MBD3_APTCP_BOUND", "MBD3_PATH_VERIFIED_QUIC_GEN_1", "MBD3_CARRIER_LOST",
                "MBD3_RECOVERY_WINDOW_1", "MBD3_RECOVERY_PAUSE_SECONDS_10", "MBD3_CARRIER_RESUMED", "MBD3_RECOVERY_MS_3500",
                "MBD3_PATH_VERIFIED_HTTPS_GEN_2", "MBD3_SWITCH_QUIC_TO_HTTPS", "MBD3_CARRIER_LOST", "MBD3_CARRIER_RESUMED",
                "MBD3_RECOVERY_MS_1000", "MBD3_PATH_VERIFIED_HTTPS_GEN_2", "MBD3_CARRIER_LOST", "MBD3_RECOVERY_INTERRUPTED_MS_100")));
        for (String e:events) check(e.matches("[A-Z0-9_:-]{1,96}"));
        check("QUIC_HANDSHAKE_SMALL_OK".equals(Mbd3EventDiagnostics.quicStart(
                "2026/12/01 23:00:00 QUIC_DIAG stage=START code=SMALL_OK")));
        check(Mbd3EventDiagnostics.quicStart("QUIC_DIAG stage=START code=FAILED extra") == null);
        check(Mbd3EventDiagnostics.quicStart("QUIC_DIAG stage=START code=UNKNOWN") == null);
        events.clear();
        for (String marker : List.of("DEADLINE", "BUILD_HTTPS", "EXCHANGE_QUIC", "HTTP_502_QUIC", "REPLY_HTTPS",
                "HTTP_999_QUIC", "HTTP_403_UNKNOWN", "REPLY_QUIC sensitive", "DEADLINE\nextra"))
            d.accept(p + "PREFLIGHT_" + marker, 7102);
        check(events.equals(List.of("MBD3_PREFLIGHT_DEADLINE", "MBD3_PREFLIGHT_BUILD_HTTPS",
                "MBD3_PREFLIGHT_EXCHANGE_QUIC", "MBD3_PREFLIGHT_HTTP_502_QUIC", "MBD3_PREFLIGHT_REPLY_HTTPS")));
        for (String e:events) check(e.matches("[A-Z0-9_:-]{1,96}"));
        System.out.println("Beta52Diagnostics OK");
    }
}
