package io.mbox.android;

import java.util.concurrent.*;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;

/** Bounded, non-authenticating preparation only. Never opens an MBox session. */
final class TransportRace implements AutoCloseable {
    static final long BUDGET_MS = 2500;
    // At most two workers, including canceled probes still unwinding native IO.
    // No queue of stale work, no permanent workers, and no idle network polling.
    private static final ExecutorService WORKERS = new ThreadPoolExecutor(0, 2, 1,
            TimeUnit.SECONDS, new SynchronousQueue<>(), r -> {
                Thread t = new Thread(r, "MBox-transport-probe"); t.setDaemon(true); return t;
            });
    private final ExecutorCompletionService<TransportPolicy.Path> completions = new ExecutorCompletionService<>(WORKERS);
    private final BooleanSupplier current;
    private final Consumer<String> event;
    private final long deadline;
    private Future<TransportPolicy.Path> quic, https;
    private boolean httpsWon;

    TransportRace(boolean enabled, Callable<Boolean> q, Callable<Boolean> h,
                  BooleanSupplier current, Consumer<String> event, long budgetMs) {
        this.current = current;
        this.event = event;
        deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(budgetMs);
        if (!enabled || !current.getAsBoolean()) return;
        try {
            quic = completions.submit(() -> ready(q, TransportPolicy.Path.QUIC));
            https = completions.submit(() -> ready(h, TransportPolicy.Path.HTTPS));
            event.accept("TRANSPORT_RACE_STARTED");
        } catch (RejectedExecutionException busy) { close(); quic = https = null; }
    }

    private TransportPolicy.Path ready(Callable<Boolean> probe, TransportPolicy.Path path) throws Exception {
        if (Thread.currentThread().isInterrupted() || !current.getAsBoolean()) return null;
        return probe.call() && System.nanoTime() <= deadline && current.getAsBoolean() ? path : null;
    }

    private TransportPolicy.Path result(Future<TransportPolicy.Path> f) throws InterruptedException {
        try { return f.get(); }
        catch (ExecutionException | CancellationException failed) { return null; }
    }

    TransportPolicy.Path select(TransportPolicy.Path fallback) throws InterruptedException {
        if (quic == null || https == null) return fallback;
        int received = 0;
        while (received < 2 && current.getAsBoolean()) {
            long left = deadline - System.nanoTime();
            if (left <= 0) break;
            Future<TransportPolicy.Path> f = completions.poll(Math.min(left, TimeUnit.MILLISECONDS.toNanos(100)), TimeUnit.NANOSECONDS);
            if (f == null) continue;
            received++;
            TransportPolicy.Path candidate = result(f);
            if (candidate == null || !current.getAsBoolean()) continue;
            if (candidate == TransportPolicy.Path.QUIC) https.cancel(true);
            else httpsWon = true;
            event.accept("TRANSPORT_RACE_" + candidate.name() + "_READY");
            return candidate;
        }
        close();
        event.accept("TRANSPORT_RACE_NO_READY");
        return fallback; // Failure of HEAD/H3 isn't proof that an authenticated OPEN would fail.
    }

    /** Keep a late QUIC result only from the same bounded preparation window. */
    boolean lateQuicReady() throws InterruptedException {
        if (!httpsWon || quic == null) return false;
        while (current.getAsBoolean()) {
            if (quic.isDone()) return acceptLate(result(quic));
            long left = deadline - System.nanoTime();
            if (left <= 0) break;
            try {
                return acceptLate(quic.get(Math.min(left, TimeUnit.MILLISECONDS.toNanos(100)), TimeUnit.NANOSECONDS));
            } catch (TimeoutException pending) { /* Check generation again. */ }
            catch (ExecutionException | CancellationException failed) { return false; }
        }
        return false;
    }

    private boolean acceptLate(TransportPolicy.Path path) {
        if (path != TransportPolicy.Path.QUIC || !current.getAsBoolean()) return false;
        event.accept("TRANSPORT_RACE_QUIC_LATE_READY");
        return true;
    }

    // After one race, a short-lived reconnect must respect the existing
    // adaptive cooldown. A new physical network always gets a fresh chance.
    static final class Gate {
        private long generation = Long.MIN_VALUE, nextAt;
        boolean admit(long gen, long nowMs) {
            if (gen == generation && nowMs < nextAt) return false;
            generation = gen;
            nextAt = nowMs + TransportPolicy.STABLE_QUIC_MS;
            return true;
        }
    }

    @Override public void close() {
        if (quic != null) quic.cancel(true);
        if (https != null) https.cancel(true);
    }
}
