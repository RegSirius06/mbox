package io.mbox.android;

public final class CoreExitReasonHarness {
    private static void eq(String expected, String actual) {
        if (!java.util.Objects.equals(expected, actual))
            throw new AssertionError("expected=" + expected + " actual=" + actual);
    }
    public static void main(String[] args) {
        eq("CORE_FATAL_HEALTH", CoreExitReason.eventLabel("2026/11/30 12:00:00 NET stage=PROCESS code=CORE_FATAL_HEALTH"));
        eq("CORE_FATAL_UP_SESSION_LOST", CoreExitReason.eventLabel("NET stage=PROCESS code=CORE_FATAL_UP_SESSION_LOST"));
        eq(null, CoreExitReason.eventLabel("NET stage=PROCESS code=CORE_FATAL_SECRET"));
        eq(null, CoreExitReason.eventLabel("STREAM server error: NET stage=PROCESS code=CORE_FATAL_HEALTH"));
        eq(null, CoreExitReason.eventLabel("NET stage=PROCESS code=CORE_FATAL_HEALTH token=secret"));
        eq(null, CoreExitReason.eventLabel("NET stage=PROCESS code=CORE_FATAL_HEALTH\nsecret"));
        eq(null, CoreExitReason.eventLabel(null));
        System.out.println("CoreExitReason OK");
    }
}
