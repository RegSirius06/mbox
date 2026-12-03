package io.mbox.android;

/** Wall-clock guard for logical recovery, including suspended devices. */
final class Mbd3Recovery {
    static final long RECOVERY_LIMIT_MS = 1_720_000L;
    static boolean expired(long since, long now) {
        return since > 0 && now >= since && now - since >= RECOVERY_LIMIT_MS;
    }
    private Mbd3Recovery() {}
}
