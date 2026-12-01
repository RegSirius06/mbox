package io.mbox.android;

import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.BatteryManager;
import android.os.Debug;
import android.os.PowerManager;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

/** Local, low-frequency samples. No alarms, wake locks, network traffic or root. */
final class ResourceDiagnostics implements AutoCloseable {
    private final Context app;
    private final Supplier<String> session;
    private final ScheduledExecutorService worker = Executors.newSingleThreadScheduledExecutor(r -> {
        Thread t = new Thread(r, "MBox-resource-journal");
        t.setDaemon(true);
        return t;
    });
    private boolean started, closed;

    ResourceDiagnostics(Context context, Supplier<String> session) {
        this.app = context.getApplicationContext();
        this.session = session;
    }

    synchronized void start() {
        if (started || closed) return;
        started = true;
        worker.scheduleWithFixedDelay(this::sample, 0, 5, TimeUnit.MINUTES);
    }

    private void sample() {
        try {
            String context = session.get();
            if (context == null) return; // stopped; don't collect idle app data
            PowerManager power = app.getSystemService(PowerManager.class);
            MBoxEventLog.event(app, "RES_CONTEXT_" + context + "_SCREEN_"
                    + (power == null ? "NA" : power.isInteractive() ? "ON" : "OFF")
                    + "_DOZE_" + (power == null ? "NA" : power.isDeviceIdleMode() ? "1" : "0"));
            Debug.MemoryInfo memory = new Debug.MemoryInfo();
            Debug.getMemoryInfo(memory);
            MBoxEventLog.event(app, "RES_APP_PSS_KIB_" + nonnegative(memory.getTotalPss())
                    + "_CPU_MS_" + nonnegative(android.os.Process.getElapsedCpuTime()));
            BatteryManager battery = app.getSystemService(BatteryManager.class);
            Intent status = app.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
            int level = status == null ? -1 : status.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
            int scale = status == null ? -1 : status.getIntExtra(BatteryManager.EXTRA_SCALE, -1);
            int plugged = status == null ? -1 : status.getIntExtra(BatteryManager.EXTRA_PLUGGED, -1);
            long pct = level >= 0 && scale > 0 && level <= scale ? 100L * level / scale : -1;
            MBoxEventLog.event(app, "RES_DEVICE_BATTERY_PCT_" + nonnegative(pct)
                    + "_CHARGE_UAH_" + nonnegative(property(battery, BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER))
                    + "_PLUGGED_" + nonnegative(plugged));
            MBoxEventLog.event(app, "RES_DEVICE_CURRENT_AVG_UA_"
                    + signed(property(battery, BatteryManager.BATTERY_PROPERTY_CURRENT_AVERAGE)));
        } catch (RuntimeException unavailable) {
            MBoxEventLog.event(app, "RES_SAMPLE_UNAVAILABLE");
        }
    }

    private static long property(BatteryManager battery, int id) {
        if (battery == null) return Long.MIN_VALUE;
        try { return battery.getLongProperty(id); }
        catch (RuntimeException unavailable) { return Long.MIN_VALUE; }
    }
    private static String nonnegative(long v) { return v < 0 ? "NA" : Long.toString(v); }
    private static String signed(long v) {
        return v == Long.MIN_VALUE || v == Integer.MIN_VALUE ? "NA" : Long.toString(v);
    }

    @Override public synchronized void close() {
        closed = true;
        worker.shutdownNow();
    }
}
