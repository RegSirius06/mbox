package io.mbox.android;

/** Adaptive failback, bounded jitter, failed promotion and cancellation. */
public final class TransportFailbackHarness {
    private static final TransportPolicy.Mode AUTO = TransportPolicy.Mode.AUTO;
    private static final TransportPolicy.Path HTTPS = TransportPolicy.Path.HTTPS;
    private static final TransportPolicy.Path QUIC = TransportPolicy.Path.QUIC;
    private static int checked;
    private static void eq(Object want, Object got) {
        checked++;
        if (!want.equals(got)) throw new AssertionError("wanted=" + want + " got=" + got);
    }
    private static void delay(TransportPolicy p, long now, long low, long high) {
        long actual = p.lastDelay();
        eq(true, actual >= low && actual <= high);
        eq(now + actual, p.retryAt());
        eq(false, p.probeDue(AUTO, HTTPS, 1, p.retryAt() - 1));
        eq(true, p.probeDue(AUTO, HTTPS, 1, p.retryAt()));
    }
    private static void adaptiveAndBounded() {
        TransportPolicy p = new TransportPolicy();
        eq(QUIC, p.select(AUTO, 1, 5));
        long now = 10;
        eq(true, p.failed(AUTO, QUIC, 1, now));
        long[][] bounds = {{12_000, 18_000}, {24_000, 36_000}, {48_000, 72_000},
                {96_000, 144_000}, {240_000, 300_000}, {240_000, 300_000}};
        for (long[] range : bounds) {
            delay(p, now, range[0], range[1]);
            now = p.retryAt();
            eq(false, p.probeResult(1, now - 1, true));
            eq(HTTPS, p.select(AUTO, 1, now));
            eq(false, p.probeResult(1, now, false));
        }
        now = p.retryAt();
        eq(true, p.probeResult(1, now, true));
        eq(QUIC, p.select(AUTO, 1, now + 1));
        eq(0L, p.retryAt());
        eq(0L, p.lastDelay());
    }
    private static void failedPromotionDoesNotResetBackoff() {
        TransportPolicy p = new TransportPolicy();
        eq(QUIC, p.select(AUTO, 1, 5));
        eq(true, p.failed(AUTO, QUIC, 1, 10));
        delay(p, 10, 12_000, 18_000);
        long now = p.retryAt();
        eq(true, p.probeResult(1, now, true));
        eq(QUIC, p.select(AUTO, 1, now));
        // Reachable H3 but MBox verification failed or QUIC died early.
        eq(true, p.failed(AUTO, QUIC, 1, now + 1));
        delay(p, now + 1, 24_000, 36_000);
        now = p.retryAt();
        eq(true, p.probeResult(1, now, true));
        p.connected(AUTO, QUIC, 1, now);
        p.stableQuic(2); // stale stability report must not reset cooldown
        eq(true, p.failed(AUTO, QUIC, 1, now + 1));
        delay(p, now + 1, 48_000, 72_000);
        now = p.retryAt();
        eq(true, p.probeResult(1, now, true));
        p.connected(AUTO, QUIC, 1, now);
        p.stableQuic(1);
        eq(true, p.failed(AUTO, QUIC, 1, now + 120_001));
        delay(p, now + 120_001, 12_000, 18_000);
    }
    private static void httpsFailureAndNetworkReset() {
        TransportPolicy p = new TransportPolicy();
        p.failed(AUTO, QUIC, 1, 10);
        long now = p.retryAt();
        eq(false, p.probeResult(1, now, false));
        eq(false, p.failed(AUTO, HTTPS, 1, now + 1));
        eq(QUIC, p.select(AUTO, 1, now + 2));
        eq(true, p.failed(AUTO, QUIC, 1, now + 3));
        delay(p, now + 3, 48_000, 72_000);
        eq(QUIC, p.select(AUTO, 2, now + 4));
        eq(true, p.failed(AUTO, QUIC, 2, now + 5));
        eq(true, p.lastDelay() >= 12_000 && p.lastDelay() <= 18_000);
        eq(false, p.probeResult(1, p.retryAt(), true));
        eq(HTTPS, p.select(AUTO, 2, p.retryAt()));
    }
    private static void staleAndManual() {
        TransportPolicy p = new TransportPolicy();
        p.failed(AUTO, QUIC, 4, 1_000);
        eq(false, p.probeResult(9, 2_000_000, true));
        eq(false, p.probeDue(TransportPolicy.Mode.HTTPS, HTTPS, 4, 2_000_000));
        eq(false, p.probeDue(TransportPolicy.Mode.QUIC, HTTPS, 4, 2_000_000));
        eq(QUIC, p.select(AUTO, 9, 2_000_001));
        eq(0L, p.retryAt());
        p.configure(false);
        eq(QUIC, p.select(AUTO, 10, 0));
        eq(true, p.failed(AUTO, QUIC, 10, 1));
        eq(false, p.probeDue(AUTO, HTTPS, 10, Long.MAX_VALUE));
        eq(HTTPS, p.select(AUTO, 10, Long.MAX_VALUE));
    }
    public static void main(String[] args) {
        adaptiveAndBounded(); failedPromotionDoesNotResetBackoff();
        httpsFailureAndNetworkReset(); staleAndManual();
        System.out.println("TransportFailback OK: " + checked + " assertions");
    }
}
