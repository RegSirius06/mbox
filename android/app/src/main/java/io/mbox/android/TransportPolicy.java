package io.mbox.android;

import java.util.concurrent.ThreadLocalRandom;

/** One non-destructive QUIC failback schedule per underlying network generation. */
final class TransportPolicy {
    enum Mode { AUTO, HTTPS, QUIC }
    enum Path { HTTPS, QUIC }

    // A failed probe or a failed promotion increases the next cooldown.
    private static final long[] FAILBACK_DELAYS_MS = {15_000L, 30_000L, 60_000L, 120_000L, 300_000L};
    static final long FAILBACK_MAX_MS = 300_000L;
    static final long STABLE_QUIC_MS = 120_000L;
    private long networkGeneration = Long.MIN_VALUE;
    private long nextQuicCheck;
    private long scheduledDelay;
    private int backoffStep;
    private boolean failback = true;

    void configure(boolean allowFailback) {
        failback = allowFailback;
        networkGeneration = Long.MIN_VALUE;
        resetSchedule();
    }

    Path select(Mode mode, long generation, long nowMs) {
        if (mode == Mode.HTTPS) return Path.HTTPS;
        if (mode == Mode.QUIC) return Path.QUIC;
        resetOnNetworkChange(generation);
        // A due probe is not permission to skip the immediate HTTPS fallback.
        // Only a successful probe, HTTPS failure or network change clears it.
        return nextQuicCheck != 0 ? Path.HTTPS : Path.QUIC;
    }

    void connected(Mode mode, Path path, long generation, long nowMs) {
        if (mode == Mode.AUTO && path == Path.HTTPS
                && generation == networkGeneration && nextQuicCheck == 0 && failback)
            scheduleProbe(nowMs);
    }

    /** AUTO's failed QUIC candidate is followed by HTTPS in the same cycle. */
    boolean failed(Mode mode, Path path, long generation, long nowMs) {
        if (mode != Mode.AUTO) return false;
        if (path == Path.HTTPS) {
            // Failback controls probes while HTTPS is healthy, not recovery
            // when neither transport is working. Retry QUIC next cycle.
            if (networkGeneration == generation) {
                nextQuicCheck = 0;
                scheduledDelay = 0;
            }
            return false;
        }
        resetOnNetworkChange(generation);
        if (failback) scheduleProbe(nowMs);
        else {
            nextQuicCheck = Long.MAX_VALUE;
            scheduledDelay = 0;
        }
        return true;
    }

    boolean probeDue(Mode mode, Path path, long generation, long nowMs) {
        return failback && mode == Mode.AUTO && path == Path.HTTPS
                && networkGeneration == generation && nextQuicCheck != 0
                && nowMs >= nextQuicCheck;
    }

    boolean probeResult(long generation, long nowMs, boolean successful) {
        if (!failback || generation != networkGeneration || nextQuicCheck == 0
                || nowMs < nextQuicCheck) return false;
        if (successful) {
            // HTTP/3 reachability is only a candidate, not an authenticated
            // MBox session. Keep backoff until QUIC proves stable.
            nextQuicCheck = 0;
            scheduledDelay = 0;
        } else scheduleProbe(nowMs);
        return successful;
    }

    boolean preferPreparedQuic(long generation) {
        if (!failback || generation != networkGeneration) return false;
        nextQuicCheck = 0;
        scheduledDelay = 0;
        return true; // Still require a fresh authenticated OPEN and heartbeat.
    }

    void stableQuic(long generation) {
        if (networkGeneration == generation) resetSchedule();
    }

    long retryAt() { return nextQuicCheck; }
    long lastDelay() { return scheduledDelay; }
    boolean enabled() { return failback; }
    boolean confirming() { return false; }

    private void resetOnNetworkChange(long generation) {
        if (networkGeneration != generation) {
            networkGeneration = generation;
            resetSchedule();
        }
    }

    private void resetSchedule() {
        nextQuicCheck = 0;
        scheduledDelay = 0;
        backoffStep = 0;
    }

    private void scheduleProbe(long nowMs) {
        long base = FAILBACK_DELAYS_MS[backoffStep];
        long low = base * 80 / 100;
        long high = Math.min(FAILBACK_MAX_MS, base * 120 / 100);
        scheduledDelay = ThreadLocalRandom.current().nextLong(low, high + 1);
        nextQuicCheck = nowMs > Long.MAX_VALUE - scheduledDelay ? Long.MAX_VALUE
                : nowMs + scheduledDelay;
        if (backoffStep < FAILBACK_DELAYS_MS.length - 1) backoffStep++;
    }
}
