package io.mbox.android;

/** Pure Java production policy tests on a fake elapsedRealtime clock. */
public final class TransportPolicyHarness {
    private static final TransportPolicy.Mode AUTO = TransportPolicy.Mode.AUTO;
    private static final TransportPolicy.Path HTTPS = TransportPolicy.Path.HTTPS;
    private static final TransportPolicy.Path QUIC = TransportPolicy.Path.QUIC;
    private static void eq(Object want, Object got) {
        if (!want.equals(got)) throw new AssertionError("wanted=" + want + " got=" + got);
    }
    private static void autoAdaptive() {
        TransportPolicy p = new TransportPolicy();
        eq(QUIC, p.select(AUTO, 1, 100));
        eq(true, p.failed(AUTO, QUIC, 1, 120));
        long first = p.retryAt();
        eq(HTTPS, p.select(AUTO, 1, 120));
        eq(HTTPS, p.select(AUTO, 1, first - 1));
        eq(false, p.probeDue(AUTO, HTTPS, 1, first - 1));
        eq(true, p.probeDue(AUTO, HTTPS, 1, first));
        eq(HTTPS, p.select(AUTO, 1, first + 1));
        eq(false, p.probeResult(1, first, false));
        long second = p.retryAt();
        eq(false, p.probeDue(AUTO, HTTPS, 1, second - 1));
        eq(true, p.probeDue(AUTO, HTTPS, 1, second));
        eq(true, p.probeResult(1, second, true));
        eq(QUIC, p.select(AUTO, 1, second + 1));
        eq(false, p.probeDue(AUTO, HTTPS, 1, second + 1));
    }
    private static void generationsAndModes() {
        TransportPolicy p = new TransportPolicy();
        p.failed(AUTO, QUIC, 1, 1_000);
        eq(false, p.probeResult(2, 2_000_000, true));
        eq(QUIC, p.select(AUTO, 2, 2_000_001));
        eq(false, p.failed(TransportPolicy.Mode.HTTPS, HTTPS, 2, 2_000_002));
        eq(false, p.failed(TransportPolicy.Mode.QUIC, QUIC, 2, 2_000_002));
        eq(HTTPS, p.select(TransportPolicy.Mode.HTTPS, 2, 2_000_003));
        eq(QUIC, p.select(TransportPolicy.Mode.QUIC, 2, 2_000_003));
    }
    private static void disabledAndOverflow() {
        TransportPolicy p = new TransportPolicy();
        p.configure(false);
        eq(QUIC, p.select(AUTO, 1, 10));
        eq(true, p.failed(AUTO, QUIC, 1, 20));
        eq(HTTPS, p.select(AUTO, 1, Long.MAX_VALUE));
        eq(false, p.probeDue(AUTO, HTTPS, 1, Long.MAX_VALUE));
        eq(QUIC, p.select(AUTO, 2, 30));
        p.configure(true);
        p.failed(AUTO, QUIC, 3, Long.MAX_VALUE - 1);
        eq(HTTPS, p.select(AUTO, 3, Long.MAX_VALUE - 1));
    }
    private static void retryQuicAfterHttpsFailure() {
        for (boolean allowFailback : new boolean[] {true, false}) {
            TransportPolicy p = new TransportPolicy();
            p.configure(allowFailback);
            eq(QUIC, p.select(AUTO, 1, 100));
            eq(true, p.failed(AUTO, QUIC, 1, 120));
            eq(HTTPS, p.select(AUTO, 1, 121));
            p.connected(AUTO, HTTPS, 1, 122);
            eq(false, p.probeDue(AUTO, HTTPS, 1, 123));
            eq(false, p.failed(AUTO, HTTPS, 1, 124));
            eq(QUIC, p.select(AUTO, 1, 125));
            eq(true, p.failed(AUTO, QUIC, 1, 126));
            eq(HTTPS, p.select(AUTO, 1, 127));
        }
    }
    private static void staleHttpsFailureAndManualMode() {
        TransportPolicy p = new TransportPolicy();
        eq(QUIC, p.select(AUTO, 2, 100));
        eq(true, p.failed(AUTO, QUIC, 2, 101));
        eq(false, p.failed(AUTO, HTTPS, 1, 102));
        eq(false, p.failed(TransportPolicy.Mode.HTTPS, HTTPS, 2, 103));
        eq(HTTPS, p.select(AUTO, 2, 104));
        eq(HTTPS, p.select(TransportPolicy.Mode.HTTPS, 2, 105));
        eq(QUIC, p.select(TransportPolicy.Mode.QUIC, 2, 105));
    }
    public static void main(String[] args) {
        autoAdaptive(); generationsAndModes(); disabledAndOverflow();
        retryQuicAfterHttpsFailure(); staleHttpsFailureAndManualMode();
        System.out.println("TransportPolicy OK");
    }
}
