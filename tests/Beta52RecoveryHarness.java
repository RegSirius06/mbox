package io.mbox.android;

public final class Beta52RecoveryHarness {
    static void check(boolean ok) { if (!ok) throw new AssertionError("recovery contract"); }
    public static void main(String[] args) {
        check(!Mbd3Recovery.expired(0, 9999999));
        check(!Mbd3Recovery.expired(100, 1720099));
        check(Mbd3Recovery.expired(100, 1720100));
        Mbd3Recovery r = new Mbd3Recovery();
        java.util.List<String> events = new java.util.ArrayList<>();
        check(!r.wake(90000, 2000, true, events::add)); // no verified path yet
        r.verified(90000, 2000, events::add);
        r.verified(100000, 12000, events::add); // same generation, later heartbeat
        check(events.isEmpty());
        check(!r.wake(340000, 252000, true, events::add)); // screen off, CPU awake
        r.verified(340037, 252037, events::add);
        check(events.get(0).equals("MBD3_WAKE_AGE_MS_240000_SLEEP_MS_0"));
        check(events.get(1).equals("MBD3_WAKE_VERIFIED_MS_37"));
        check(!r.wake(370037, 252038, true, events::add));
        check(!r.wake(370038, 252038, false, events::add)); // HTTPS
        check(r.wake(370038, 252038, true, events::add)); // 30s suspended
        check(r.wake(530509, 262037, true, events::add));
        check(events.get(events.size()-1).equals("MBD3_WAKE_AGE_MS_190472_SLEEP_MS_180472"));
        r.verified(555544, 287072, events::add);
        check(events.get(events.size()-1).equals("MBD3_WAKE_VERIFIED_MS_25035"));
        int size = events.size();
        for (int i=1; i<=10000; i++) r.verified(555544+i, 287072+i, events::add);
        check(events.size() == size);
        System.out.println("Beta52Recovery OK");
    }
}
