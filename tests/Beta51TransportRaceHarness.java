package io.mbox.android;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import static io.mbox.android.TransportPolicy.Path.HTTPS;
import static io.mbox.android.TransportPolicy.Path.QUIC;

public final class Beta51TransportRaceHarness {
    private static void check(boolean ok, String why) {
        if (!ok) throw new AssertionError(why);
    }
    private static void await(CountDownLatch latch) throws Exception {
        check(latch.await(2, TimeUnit.SECONDS), "candidate did not run concurrently");
    }
    public static void main(String[] args) throws Exception {
        List<String> events = new ArrayList<>();
        CountDownLatch qStarted = new CountDownLatch(1), allowQ = new CountDownLatch(1);
        try (TransportRace race = new TransportRace(true,
                () -> { qStarted.countDown(); await(allowQ); return true; },
                () -> { await(qStarted); return true; }, () -> true, events::add, 2000)) {
            check(race.select(QUIC) == HTTPS, "first ready HTTPS must win");
            allowQ.countDown();
            check(race.lateQuicReady(), "late QUIC should be retained for promotion");
        }
        check(events.equals(List.of("TRANSPORT_RACE_STARTED", "TRANSPORT_RACE_HTTPS_READY", "TRANSPORT_RACE_QUIC_LATE_READY")), "bad events");
        Thread.sleep(100); // Let the two bounded workers return to the idle pool.

        CountDownLatch hStarted = new CountDownLatch(1), hCancelled = new CountDownLatch(1);
        try (TransportRace race = new TransportRace(true,
                () -> { await(hStarted); return true; },
                () -> { hStarted.countDown(); try { Thread.sleep(10_000); return true; }
                    finally { hCancelled.countDown(); } }, () -> true, e -> {}, 2000)) {
            check(race.select(HTTPS) == QUIC, "first ready QUIC must win");
            await(hCancelled);
            check(!race.lateQuicReady(), "no late promotion for already selected QUIC");
        }
        Thread.sleep(100);
        try (TransportRace race = new TransportRace(true, () -> false, () -> false, () -> true, e -> {}, 1000)) {
            check(race.select(QUIC) == QUIC, "failed preflight must not prevent authenticated attempt");
            check(!race.lateQuicReady(), "no late result when neither probe succeeds");
        }
        Thread.sleep(100);
        CountDownLatch bothStarted = new CountDownLatch(2), bothCancelled = new CountDownLatch(2);
        AtomicBoolean valid = new AtomicBoolean(true);
        java.util.concurrent.Callable<Boolean> blocked = () -> {
            bothStarted.countDown();
            try { Thread.sleep(10_000); return true; }
            finally { bothCancelled.countDown(); }
        };
        try (TransportRace race = new TransportRace(true, blocked, blocked, valid::get, e -> {}, 2000)) {
            await(bothStarted);
            valid.set(false);
            check(race.select(HTTPS) == HTTPS, "changed generation must discard results");
            await(bothCancelled);
        }
        Thread.sleep(100);
        long start = System.nanoTime();
        try (TransportRace race = new TransportRace(true, () -> { Thread.sleep(10_000); return true; },
                () -> { Thread.sleep(10_000); return true; }, () -> true, e -> {}, 100)) {
            check(race.select(HTTPS) == HTTPS, "timeout fallback");
            check(TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - start) < 1000, "race not bounded");
        }
        Thread.sleep(100);
        try (TransportRace race = new TransportRace(false, () -> { throw new AssertionError(); },
                () -> { throw new AssertionError(); }, () -> true, e -> {}, 100)) {
            check(race.select(QUIC) == QUIC, "manual/disabled mode must not probe");
        }
        TransportRace.Gate gate = new TransportRace.Gate();
        check(gate.admit(1, 0), "first race");
        check(!gate.admit(1, 119999), "flapping race not throttled");
        check(gate.admit(1, 120000), "stable window must reopen race");
        check(gate.admit(2, 120001), "network change must reopen race");
        TransportPolicy p = new TransportPolicy();
        p.configure(true); p.select(TransportPolicy.Mode.AUTO, 1, 0);
        p.failed(TransportPolicy.Mode.AUTO, QUIC, 1, 0);
        check(!p.preferPreparedQuic(2), "stale promotion");
        check(p.preferPreparedQuic(1) && p.select(TransportPolicy.Mode.AUTO, 1, 1) == QUIC, "late promotion");
        p.failed(TransportPolicy.Mode.AUTO, QUIC, 1, 2);
        check(p.lastDelay() >= 24000, "failed promotion must retain backoff");
        p.configure(false); p.select(TransportPolicy.Mode.AUTO, 1, 0);
        check(!p.preferPreparedQuic(1), "disabled failback must stay disabled");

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
