package io.mbox.android;

/** Counts consecutive unsuccessful recovery cycles, not offline waits. */
final class RecoveryBudget {
    static final int MAX_FAILURES = 15;
    private int failures;

    synchronized int recordFailedCycle() {
        if (failures < MAX_FAILURES) failures++;
        return failures;
    }

    synchronized void verified() { failures = 0; }

    synchronized void restore(int persistedFailures) {
        failures = Math.max(0, Math.min(MAX_FAILURES, persistedFailures));
    }

    synchronized void manualRetry() { failures = 0; }
    synchronized int failures() { return failures; }
    // Warning threshold only; recovery continues with bounded backoff.
    synchronized boolean exhausted() { return failures >= MAX_FAILURES; }
}
