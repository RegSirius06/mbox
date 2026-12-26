package io.mbox.android;

import java.util.function.Consumer;

/** Wall-clock guard for logical recovery, including suspended devices. */
final class Mbd3Recovery {
    static final long RECOVERY_LIMIT_MS = 1_720_000L;
    static boolean expired(long since, long now) {
        return since > 0 && now >= since && now - since >= RECOVERY_LIMIT_MS;
    }

    // Per core. Sample every validated heartbeat, even if the journal suppresses
    // repeated PATH_VERIFIED entries for the same gateway generation.
    private long verifiedAt = -1, verifiedUptime, wakeAt = -1;

    synchronized void verified(long elapsed, long uptime, Consumer<String> event) {
        verifiedAt = elapsed;
        verifiedUptime = uptime;
        if (wakeAt >= 0) {
            event.accept("MBD3_WAKE_VERIFIED_MS_" + Math.max(0, elapsed - wakeAt));
            wakeAt = -1;
        }
    }

    synchronized boolean wake(long elapsed, long uptime, boolean quic, Consumer<String> event) {
        if (verifiedAt < 0 || elapsed < verifiedAt || uptime < verifiedUptime) return false;
        long age = elapsed - verifiedAt;
        long suspended = Math.max(0, age - (uptime - verifiedUptime));
        wakeAt = elapsed;
        event.accept("MBD3_WAKE_AGE_MS_" + age + "_SLEEP_MS_" + suspended);
        return quic && suspended >= 30_000L;
    }
}
