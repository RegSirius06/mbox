package io.mbox.android;

import java.util.function.Consumer;
import java.util.function.Predicate;
import java.util.function.Supplier;

/** Coalesce updates; render current state at dispatch, not a queued phase. */
final class NotificationCoalescer {
    interface Scheduler { void schedule(Runnable task, long delayMs); }
    static final long DELAY_MS = 1000;
    private final Scheduler scheduler;
    private final Supplier<String> current;
    private final Consumer<String> display;
    private final Predicate<String> displayed;
    private boolean scheduled, verify;
    private long revision;

    NotificationCoalescer(Scheduler scheduler, Supplier<String> current,
                          Consumer<String> display, Predicate<String> displayed) {
        this.scheduler = scheduler;
        this.current = current;
        this.display = display;
        this.displayed = displayed;
    }

    synchronized void submit(boolean verifyFinalState) {
        revision++;
        verify = verifyFinalState;
        if (!scheduled) {
            scheduled = true;
            scheduler.schedule(this::flush, DELAY_MS);
        }
    }

    private void flush() {
        long version;
        boolean check;
        synchronized (this) {
            scheduled = false;
            version = revision;
            check = verify;
        }
        String text = current.get();
        if (text == null) return;
        display.accept(text);
        // One delayed readback of CONNECTED, never a periodic refresh.
        if (check) scheduler.schedule(() -> confirm(version, text), DELAY_MS);
    }

    private void confirm(long version, String text) {
        synchronized (this) { if (version != revision) return; }
        if (text.equals(current.get()) && !displayed.test(text)
                && text.equals(current.get())) display.accept(text);
    }
}
