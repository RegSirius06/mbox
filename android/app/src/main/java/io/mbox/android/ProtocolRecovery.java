package io.mbox.android;

/** Local, explicit protocol policy; no remote status code can set the mode. */
final class ProtocolRecovery {
    enum Mode { AUTO, MBD3, MBD2 }
    static final int FRESH_FAILURE_LIMIT = 3;
    static final long RECOVERY_LIMIT_MS = 1_720_000L;
    private long generation = Long.MIN_VALUE;
    private int failures;
    private boolean fallback;

    synchronized void reset() { generation = Long.MIN_VALUE; failures = 0; fallback = false; }
    synchronized boolean useMbd3(Mode mode, long network) {
        if (generation != network) { generation = network; failures = 0; fallback = false; }
        return mode == Mode.MBD3 || (mode == Mode.AUTO && !fallback);
    }
    synchronized void verifiedMbd3(long network) {
        if (network == generation) failures = 0;
    }
    synchronized boolean failedFresh(Mode mode, long network) {
        if (mode != Mode.AUTO || generation != network || fallback) return false;
        if (++failures < FRESH_FAILURE_LIMIT) return false;
        fallback = true;
        return true;
    }
    static boolean expired(long since, long now) {
        return since > 0 && now >= since && now - since >= RECOVERY_LIMIT_MS;
    }
}
