package io.mbox.android;

public final class Beta51DiagnosticsHarness {
    private static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    public static void main(String[] args) {
        CoreDiagnostics d = new CoreDiagnostics();
        check(CoreDiagnostics.healthVerified("2026/12/01 01:00:00 NET stage=MBOX_HEALTH code=OK"));
        check(!CoreDiagnostics.healthVerified("STREAM 1 server error: NET stage=MBOX_HEALTH code=OK"));
        check(CoreDiagnostics.parseCorePid("NET stage=PROCESS code=CORE_PID pid=42") == 42);
        check(CoreDiagnostics.parseCorePid("STREAM error NET stage=PROCESS code=CORE_PID pid=42") == 0);
        check("CORE_HTTP_DOWN_500".equals(CoreDiagnostics.httpFailure("NET stage=HTTP code=FAIL_DOWN_500")));
        check("CORE_HTTP_UP_TIMEOUT".equals(CoreDiagnostics.httpFailure("NET stage=HTTP code=FAIL_UP_TIMEOUT")));
        check(CoreDiagnostics.httpFailure("NET stage=HTTP code=FAIL_OPEN_500 https://secret.invalid") == null);
        check(d.describe(0).contains("No core sample yet"));
        check("CORE_BUILD_1_0_0_BETA_5_D4CACC8".equals(d.acceptBuild("2026/12/01 01:00:00 NET stage=PROCESS code=CORE_BUILD 1.0.0-beta.5-d4cacc8")));
        check(d.acceptBuild("NET stage=PROCESS code=CORE_BUILD https://secret.invalid") == null);
        String stats = "NET stage=STATS code=CORE_STATS tcp_up=12 tcp_down=34 udp_up=5 udp_down=6 udp_up_bytes=78 udp_down_bytes=90 tcp_flows=2 udp_flows=1";
        check(d.acceptStats(stats, 1000));
        check(d.describe(4000).contains("12 / 34"));
        check(d.describe(4000).contains("5 / 6"));
        check(d.describe(4000).contains("Core sample age: 3 s"));
        check(!d.acceptStats(stats + " secret", 4000));
        check(!d.acceptStats(stats.replace("tcp_up=12", "tcp_up=18446744073709551616"), 4000));
        check(d.describe(4000).contains("Core sample age: 3 s"));
        for (int i = 1; i <= 4; i++) {
            String name = "🇰🇿 Казахстан " + i;
            check(ProfileFlag.label(name).equals(name));
        }
        check(ProfileFlag.label("Дания 🇩🇰").equals("Дания 🇩🇰"));
        check(ProfileFlag.label("🚀 Custom").equals("🚀 Custom"));
        check(ProfileFlag.label("☀️ Custom").equals("☀️ Custom"));
        check(ProfileFlag.label("Kazakhstan 1").equals("○ Kazakhstan 1"));
        check(ProfileFlag.label("dk").equals("○ dk"));
        check(ProfileFlag.label(null).equals("○"));
        System.out.println("Beta51Diagnostics OK");
    }
}
