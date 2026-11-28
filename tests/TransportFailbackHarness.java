package io.mbox.android;

/** Verify 30-minute failback, cancellation and no backoff/confirmation legacy. */
public final class TransportFailbackHarness {
    private static final TransportPolicy.Mode AUTO = TransportPolicy.Mode.AUTO;
    private static final TransportPolicy.Path HTTPS = TransportPolicy.Path.HTTPS;
    private static final TransportPolicy.Path QUIC = TransportPolicy.Path.QUIC;
    private static int checked;
    private static void eq(Object want, Object got) {
        checked++;
        if (!want.equals(got)) throw new AssertionError("wanted=" + want + " got=" + got);
    }
    private static void failbackExactly30Minutes() {
        TransportPolicy p = new TransportPolicy();
        eq(QUIC, p.select(AUTO, 1, 5));
        eq(true, p.failed(AUTO, QUIC, 1, 10));
        eq(1_800_010L, p.retryAt());
        eq(false, p.probeDue(AUTO, HTTPS, 1, 1_800_009));
        eq(true, p.probeDue(AUTO, HTTPS, 1, 1_800_010));
        eq(false, p.probeResult(1, 1_800_010, false));
        eq(3_600_010L, p.retryAt());
        eq(true, p.probeDue(AUTO, HTTPS, 1, 3_600_010));
        eq(true, p.probeResult(1, 3_600_011, true));
        eq(QUIC, p.select(AUTO, 1, 3_600_012));
        eq(0L, p.retryAt());
        eq(1_800_000L, TransportPolicy.FAILBACK_INTERVAL_MS);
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
        failbackExactly30Minutes(); staleAndManual();
        System.out.println("TransportFailback OK: " + checked + " assertions");
    }
}
