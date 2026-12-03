package io.mbox.android;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class Beta51TransportRaceHarness {
    private static void check(boolean ok, String why) {
        if (!ok) throw new AssertionError(why);
    }
    public static void main(String[] args) throws Exception {
        List<Runnable> tasks = new ArrayList<>();
        List<String> notifications = new ArrayList<>();
        NotificationCoalescer coalescer = new NotificationCoalescer((task, delay) -> {
            check(delay == 1000, "notification rate limit"); tasks.add(task);
        }, notifications::add);
        for (int i = 0; i < 20; i++) coalescer.submit("phase " + i);
        coalescer.submit("Connected via QUIC");
        check(tasks.size() == 1, "notification burst not coalesced");
        tasks.remove(0).run();
        check(notifications.equals(List.of("Connected via QUIC")), "final notification lost");
        coalescer.submit("Recovering"); coalescer.submit("Connected via HTTPS");
        check(tasks.size() == 1, "second burst not coalesced");
        tasks.remove(0).run();
        check(notifications.equals(List.of("Connected via QUIC", "Connected via HTTPS")), "second final notification lost");
        check(tasks.isEmpty(), "idle notification polling");
        System.out.println("Beta51TransportRace OK");
    }
}
