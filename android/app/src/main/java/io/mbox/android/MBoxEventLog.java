package io.mbox.android;

import android.content.Context;
import android.net.Uri;
import android.os.Handler;
import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

/** Bounded, private event journal: no raw traffic, destinations, identifiers or core stderr. */
final class MBoxEventLog {
    private static final int MAX_FILE = 512 * 1024;
    private static final Object DISK = new Object();
    private static volatile boolean unavailable;
    private static long sequence;
    private static final java.util.concurrent.atomic.AtomicLong lost = new java.util.concurrent.atomic.AtomicLong();
    private static long reported;
    static String status() { return unavailable ? "unavailable (disk error)" : "enabled (max 2 x 512 KiB)"; }
    private static final ThreadPoolExecutor WRITER = new ThreadPoolExecutor(1, 1, 0L,
            TimeUnit.MILLISECONDS, new ArrayBlockingQueue<>(256), r -> {
                Thread t = new Thread(r, "MBox-event-journal");
                t.setDaemon(true);
                return t;
            }, (task, executor) -> lost.incrementAndGet());

    private static File directory(Context c) { return new File(c.getFilesDir(), "event-journal"); }
    private static File current(Context c) { return new File(directory(c), "current.log"); }
    private static File previous(Context c) { return new File(directory(c), "previous.log"); }
    private static File dayFile(Context c) { return new File(directory(c), "current-day.txt"); }

    /** Only explicit stable event labels are accepted: never persist arbitrary exception text. */
    static synchronized void event(Context context, String label) {
        Context app = context.getApplicationContext();
        Instant stamp = Instant.now();
        long before = lost.get();
        String record = JournalRecord.format(label, stamp, android.os.SystemClock.elapsedRealtime(),
                ++sequence, before - reported);
        if (record == null) return;
        String date = stamp.atZone(ZoneOffset.UTC).toLocalDate().toString();
        WRITER.execute(() -> {
            synchronized (DISK) {
                try {
                    File dir = directory(app);
                    if (!dir.isDirectory() && !dir.mkdirs()) return;
                    File active = current(app), prev = previous(app), day = dayFile(app);
                    String priorDay = day.isFile() ? new String(Files.readAllBytes(day.toPath()), StandardCharsets.UTF_8).trim() : date;
                    byte[] line = record.getBytes(StandardCharsets.UTF_8);
                    if (!date.equals(priorDay) || active.length() + line.length > MAX_FILE) {
                        if (active.isFile()) Files.move(active.toPath(), prev.toPath(),
                                StandardCopyOption.REPLACE_EXISTING);
                        Files.write(day.toPath(), date.getBytes(StandardCharsets.UTF_8));
                    } else if (!day.isFile()) {
                        Files.write(day.toPath(), date.getBytes(StandardCharsets.UTF_8));
                    }
                    try (FileOutputStream out = new FileOutputStream(active, true)) {
                        out.write(line);
                    }
                    unavailable = false;
                } catch (Exception ignored) {
                    unavailable = true; /* Disk failures must never block VPN/UI. */
                }
            }
        });
        if (lost.get() == before) reported = before;
    }

    // Wait behind pending writes only on the export/clear worker.
    private static void drain() throws InterruptedException {
        java.util.concurrent.CountDownLatch barrier = new java.util.concurrent.CountDownLatch(1);
        WRITER.prestartCoreThread();
        if (!WRITER.getQueue().offer(barrier::countDown, 5, TimeUnit.SECONDS)
                || !barrier.await(5, TimeUnit.SECONDS)) throw new InterruptedException();
    }

    static void export(Context context, Uri target, Handler ui, Runnable success, Runnable failure) {
        Context app = context.getApplicationContext();
        new Thread(() -> {
            try {
                drain();
                byte[] header = JournalSnapshot.capture(app, lost.get()).getBytes(StandardCharsets.UTF_8);
                byte[] snapshot;
                synchronized (DISK) {
                    byte[] old = previous(app).isFile() ? Files.readAllBytes(previous(app).toPath()) : new byte[0];
                    byte[] now = current(app).isFile() ? Files.readAllBytes(current(app).toPath()) : new byte[0];
                    snapshot = new byte[old.length + now.length];
                    System.arraycopy(old, 0, snapshot, 0, old.length);
                    System.arraycopy(now, 0, snapshot, old.length, now.length);
                }
                try (OutputStream out = app.getContentResolver().openOutputStream(target, "wt")) {
                    if (out == null) throw new java.io.IOException("Export unavailable");
                    out.write(header);
                    out.write(snapshot);
                    out.flush();
                }
                ui.post(success);
            } catch (Exception error) { ui.post(failure); }
        }, "MBox-event-export").start();
    }
    static void clear(Context context, Handler ui, Runnable done) {
        Context app = context.getApplicationContext();
        new Thread(() -> {
            try { drain(); } catch (InterruptedException interrupted) { return; }
            synchronized (DISK) {
                current(app).delete();
                previous(app).delete();
                dayFile(app).delete();
            }
            ui.post(done);
        }, "MBox-event-clear").start();
    }
    private MBoxEventLog() {}
}
