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
        b.connectedFor(0);
        check(b.failures() == 0, "offline wait must not consume attempts");
        for (int i = 1; i <= 5; i++) {
            check(b.recordFailedCycle() == i, "failed cycle " + i);
            check(b.exhausted() == (i == 5), "terminal boundary");
        }
        check(b.recordFailedCycle() == 5, "terminal budget saturates");
        b.connectedFor(119_999);
        check(b.exhausted(), "short connections do not erase previous failures");
        b.manualRetry();
        check(b.failures() == 0 && !b.exhausted(), "explicit retry resets budget");
        b.recordFailedCycle();
        b.connectedFor(120_000);
        check(b.failures() == 0, "stable connection resets the budget");
        b.restore(-7);
        check(b.failures() == 0, "invalid negative persisted budget");
        b.restore(100);
        check(b.exhausted() && b.failures() == 5, "restored terminal remains terminal");
        System.out.println("RecoveryBudget OK");
    }
}
