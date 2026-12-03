package io.mbox.android;

public final class Beta52RecoveryHarness {
    static void check(boolean ok) { if (!ok) throw new AssertionError("recovery contract"); }
    public static void main(String[] args) {
        check(!Mbd3Recovery.expired(0, 9999999));
        check(!Mbd3Recovery.expired(100, 1720099));
        check(Mbd3Recovery.expired(100, 1720100));
        System.out.println("Beta52Recovery OK");
    }
}
