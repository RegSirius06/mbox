package io.mbox.android;

public final class Beta52RecoveryHarness {
    static void check(boolean ok) { if (!ok) throw new AssertionError("recovery contract"); }
    public static void main(String[] args) {
        ProtocolRecovery p = new ProtocolRecovery();
        ProtocolRecovery.Mode a = ProtocolRecovery.Mode.AUTO;
        check(p.useMbd3(a, 1));
        check(!p.failedFresh(a, 1));
        check(!p.failedFresh(a, 1));
        p.verifiedMbd3(1);
        check(!p.failedFresh(a, 1));
        check(!p.failedFresh(a, 2));
        check(!p.failedFresh(a, 1));
        check(p.failedFresh(a, 1));
        check(!p.useMbd3(a, 1));
        check(!p.failedFresh(a, 1));
        check(p.useMbd3(ProtocolRecovery.Mode.MBD3, 1));
        check(!p.useMbd3(ProtocolRecovery.Mode.MBD2, 1));
        check(p.useMbd3(a, 2));
        for (int i=0;i<20;i++) check(!p.failedFresh(ProtocolRecovery.Mode.MBD3, 2));
        check(p.useMbd3(a, 2));
        p.reset();
        check(p.useMbd3(a, 2));
        check(!ProtocolRecovery.expired(0, 9999999));
        check(!ProtocolRecovery.expired(100, 1720099));
        check(ProtocolRecovery.expired(100, 1720100));
        System.out.println("Beta52Recovery OK");
    }
}
