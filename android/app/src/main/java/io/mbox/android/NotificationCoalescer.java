package io.mbox.android;

import java.util.function.Consumer;

/** Coalesce rapid phases so Android's notification rate limit cannot drop the final state. */
final class NotificationCoalescer {
    interface Scheduler { void schedule(Runnable task, long delayMs); }
    static final long DELAY_MS = 1000;
    private final Scheduler scheduler;
    private final Consumer<String> display;
    private String latest;
    private boolean scheduled;

    NotificationCoalescer(Scheduler scheduler, Consumer<String> display) {
        this.scheduler = scheduler;
        this.display = display;
    }

    synchronized void submit(String text) {
        latest = text;
        if (!scheduled) {
            scheduled = true;
            scheduler.schedule(this::flush, DELAY_MS);
        }
    }

    private void flush() {
        String text;
        synchronized (this) { text = latest; latest = null; scheduled = false; }
        if (text != null) display.accept(text);
    }
}
