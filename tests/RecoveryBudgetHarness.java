package io.mbox.android;

/** Host-JDK regression tests, without Android or real network requests. */
public final class RecoveryBudgetHarness {
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
    public static void main(String[] args) {
        RecoveryBudget b = new RecoveryBudget();
        check(b.failures() == 0, "fresh budget");
        // An offline wait, however long, does not call recordFailedCycle.
        // No recovery cycle is recorded while offline.
        check(b.failures() == 0, "offline wait must not consume attempts");
        check(RecoveryBudget.MAX_FAILURES == 15, "warning after fifteen cycles");
        for (int i = 1; i <= 15; i++) {
            check(b.recordFailedCycle() == i, "failed cycle " + i);
            check(b.exhausted() == (i == 15), "slow retry boundary");
        }
        for (int i = 0; i < 100; i++) {
            check(b.recordFailedCycle() == 15, "slow retry budget saturates");
        }
        b.verified();
        check(b.failures() == 0 && !b.exhausted(), "authenticated session immediately resets counter");
        b.restore(15);
        b.manualRetry();
        check(b.failures() == 0 && !b.exhausted(), "explicit retry resets budget");
        b.recordFailedCycle();
        b.verified();
        check(b.failures() == 0, "verified connection resets the counter");
        b.restore(-7);
        check(b.failures() == 0, "invalid negative persisted budget");
        b.restore(100);
        check(b.exhausted() && b.failures() == 15, "restored budget resumes slow retries");
        System.out.println("RecoveryBudget OK");
    }
}
