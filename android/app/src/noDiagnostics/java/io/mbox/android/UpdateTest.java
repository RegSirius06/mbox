package io.mbox.android;

import android.app.Activity;
import io.mbox.android.ReleaseUpdates.Offer;

/** Compile-time disabled counterpart; no diagnostic implementation. */
final class UpdateTest {
    static final boolean ENABLED = false;
    static final class TestRun { Offer offer; }
    static TestRun currentRun() { return null; }
    static boolean isOffer(Offer offer) { return false; }
    static void endTest(Offer offer) { }
    static void choose(Activity a) { }
    static void begin(Activity a) { }
    private UpdateTest() {}
}
