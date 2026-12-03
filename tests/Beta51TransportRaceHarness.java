package io.mbox.android;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

public final class Beta51TransportRaceHarness {
    private static void check(boolean ok, String why) {
        if (!ok) throw new AssertionError(why);
    }
    public static void main(String[] args) {
        List<Runnable> tasks = new ArrayList<>();
        List<String> notifications = new ArrayList<>();
        AtomicReference<String> state = new AtomicReference<>("Connecting");
        AtomicReference<String> displayed = new AtomicReference<>("Checking authenticated remote response");
        NotificationCoalescer coalescer = new NotificationCoalescer((task, delay) -> {
            check(delay == 1000, "notification rate limit"); tasks.add(task);
        }, state::get, notifications::add, text -> text.equals(displayed.get()));
        for (int i = 0; i < 20; i++) { state.set("phase " + i); coalescer.submit(false); }
        state.set("Connected via QUIC"); coalescer.submit(true);
        check(tasks.size() == 1, "notification burst not coalesced");
        tasks.remove(0).run();
        check(notifications.equals(List.of("Connected via QUIC")), "final notification lost");
        // Simulate Android retaining the old notification after the first publish.
        tasks.remove(0).run();
        check(notifications.equals(List.of("Connected via QUIC", "Connected via QUIC")), "missing bounded retry");
        check(tasks.isEmpty(), "retry must not poll");
        state.set("Recovering"); coalescer.submit(false);
        state.set("Connected via HTTPS"); coalescer.submit(true);
        tasks.remove(0).run();
        displayed.set("Connected via HTTPS");
        tasks.remove(0).run();
        check(notifications.size() == 3, "confirmed final notification must not retry");
        state.set("Connected via QUIC"); coalescer.submit(true);
        tasks.remove(0).run();
        state.set("Waiting for physical network"); coalescer.submit(false);
        tasks.remove(0).run(); // old CONNECTED readback must not publish
        tasks.remove(0).run();
        check(notifications.size() == 5 && notifications.get(4).equals("Waiting for physical network"), "stale connected retry");
        state.set("Connected via QUIC"); coalescer.submit(true);
        tasks.remove(0).run();
        state.set(null); // service stopped before delayed readback
        tasks.remove(0).run();
        check(notifications.size() == 6 && tasks.isEmpty(), "stopped service notification resurrected");
        System.out.println("Beta51TransportRace OK");
    }
}
