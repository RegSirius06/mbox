package io.mbox.android;

import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import java.util.concurrent.TimeUnit;

/** Keep the protected gateways up while the Go core sends its final CLOSE. */
final class CoreShutdown {
    static void request(Process core, int pid) {
        if (!core.isAlive()) return;
        if (pid > 0) {
            try {
                Os.kill(pid, OsConstants.SIGTERM);
                return;
            } catch (ErrnoException | SecurityException ignored) { }
        }
        core.destroy();
    }

    // Stop interrupts the supervisor to wake it. That interrupt must not cancel
    // the grace period. Further interrupts cannot extend its absolute deadline.
    static boolean finish(Process core, int pid) {
        boolean interrupted = Thread.interrupted();
        try {
            request(core, pid);
            long end = System.nanoTime() + TimeUnit.SECONDS.toNanos(2);
            while (core.isAlive()) {
                long left = end - System.nanoTime();
                try {
                    if (left > 0 && core.waitFor(left, TimeUnit.NANOSECONDS)) return true;
                    if (core.isAlive()) {
                        core.destroyForcibly();
                        return false;
                    }
                } catch (InterruptedException wake) {
                    interrupted = true;
                }
            }
            return true;
        } finally {
            if (interrupted) Thread.currentThread().interrupt();
        }
    }
}
