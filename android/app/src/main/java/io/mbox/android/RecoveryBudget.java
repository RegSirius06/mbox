package io.mbox.android;

/** One supervisor-owned failure budget. Waiting for physical network never charges it. */
final class RecoveryBudget {
    static final int MAX_FAILURES = 5;
    static final long STABLE_MS = 120_000L;
    private int failures;

    synchronized int recordFailedCycle() {
        if (failures < MAX_FAILURES) failures++;
        return failures;
    }

    synchronized void connectedFor(long elapsedMs) {
        if (elapsedMs >= STABLE_MS) failures = 0;
    }

    synchronized void restore(int persistedFailures) {
        failures = Math.max(0, Math.min(MAX_FAILURES, persistedFailures));
    }

    synchronized void manualRetry() { failures = 0; }
    synchronized int failures() { return failures; }
    // Only the quick-retry budget is exhausted. This never requires a manual retry.
    synchronized boolean exhausted() { return failures >= MAX_FAILURES; }
}
