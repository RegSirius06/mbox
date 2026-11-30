package io.mbox.android;

/** One non-destructive QUIC failback schedule per underlying network generation. */
final class TransportPolicy {
    enum Mode { AUTO, HTTPS, QUIC }
    enum Path { HTTPS, QUIC }

    static final long FAILBACK_INTERVAL_MS = 30 * 60_000L;
    static final long STABLE_QUIC_MS = 120_000L;
    private long networkGeneration = Long.MIN_VALUE;
    private long nextQuicCheck;
    private boolean failback = true;

    void configure(boolean allowFailback) {
        failback = allowFailback;
        networkGeneration = Long.MIN_VALUE;
        nextQuicCheck = 0;
    }

    Path select(Mode mode, long generation, long nowMs) {
        if (mode == Mode.HTTPS) return Path.HTTPS;
        if (mode == Mode.QUIC) return Path.QUIC;
        resetOnNetworkChange(generation);
        return nextQuicCheck == Long.MAX_VALUE || (nextQuicCheck != 0 && nowMs < nextQuicCheck)
                ? Path.HTTPS : Path.QUIC;
    }

    void connected(Mode mode, Path path, long generation, long nowMs) {
        if (mode == Mode.AUTO && path == Path.HTTPS
                && generation == networkGeneration && nextQuicCheck == 0 && failback)
            nextQuicCheck = deadline(nowMs);
    }

    /** AUTO's failed QUIC candidate is followed by HTTPS in the same cycle. */
    boolean failed(Mode mode, Path path, long generation, long nowMs) {
        if (mode != Mode.AUTO) return false;
        if (path == Path.HTTPS) {
            // Failback controls probes while HTTPS is healthy, not recovery
            // when neither transport is working. Retry QUIC next cycle.
            if (networkGeneration == generation) nextQuicCheck = 0;
            return false;
        }
        resetOnNetworkChange(generation);
        nextQuicCheck = failback ? deadline(nowMs) : Long.MAX_VALUE;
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
        nextQuicCheck = successful ? 0 : deadline(nowMs);
        return successful;
    }

    void stableQuic(long generation) {
        if (networkGeneration == generation) nextQuicCheck = 0;
    }

    long retryAt() { return nextQuicCheck; }
    long lastDelay() { return nextQuicCheck == 0 ? 0 : FAILBACK_INTERVAL_MS; }
    boolean enabled() { return failback; }
    boolean confirming() { return false; }

    private void resetOnNetworkChange(long generation) {
        if (networkGeneration != generation) {
            networkGeneration = generation;
            nextQuicCheck = 0;
        }
    }

    private static long deadline(long nowMs) {
        return nowMs > Long.MAX_VALUE - FAILBACK_INTERVAL_MS ? Long.MAX_VALUE
                : nowMs + FAILBACK_INTERVAL_MS;
    }
}
