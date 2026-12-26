package io.mbox.android;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.os.SystemClock;

import java.util.ArrayDeque;
import java.util.Objects;

/** Advisory only: never starts, stops, probes or changes a VPN. */
final class MaintenanceAdvice {
    enum Kind { NONE, WIFI, CELLULAR, OTHER }
    static final long AUTO_WINDOW_MS = 600_000L;
    static final long MANUAL_WINDOW_MS = 300_000L;
    static final long LONG_RECOVERY_MS = 60_000L;
    private static final long RETRY_POST_MS = 60_000L;
    private static final long SAMPLE_MS = 3_000L;

    private final ArrayDeque<Long> automatic = new ArrayDeque<>(), manual = new ArrayDeque<>();
    private Network network;
    private Kind kind = Kind.NONE;
    private boolean known, active, enabled, offered, prolonged;
    private long recoverySince = -1, lastAttempt = -1, lastSample = -1;

    private static Kind kind(ConnectivityManager cm, Network network) {
        if (cm == null || network == null) return Kind.NONE;
        NetworkCapabilities caps = cm.getNetworkCapabilities(network);
        if (caps == null || caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)
                || !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)
                || !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)) return Kind.NONE;
        if (caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) return Kind.WIFI;
        if (caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)) return Kind.CELLULAR;
        return Kind.OTHER;
    }

    private void clearEpisode(Context c) {
        automatic.clear();
        manual.clear();
        offered = prolonged = false;
        recoverySince = lastAttempt = -1;
        StabilitySettings.cancelOffer(c);
    }

    private void updateEpisode(Context c, ConnectivityManager cm, Network next) {
        Kind nextKind = kind(cm, next);
        boolean nextActive = StabilitySettings.active(c), nextEnabled = StabilitySettings.recommendations(c);
        boolean changed = !known || kind != nextKind || !Objects.equals(network, next);
        if (changed) MBoxEventLog.event(c, "UNDERLYING_" + nextKind.name());
        if (changed || active != nextActive || enabled != nextEnabled) clearEpisode(c);
        known = true;
        network = next;
        kind = nextKind;
        active = nextActive;
        enabled = nextEnabled;
    }

    // Existing network callback and supervisor samples only. No extra wake-ups.
    synchronized void observe(Context c, ConnectivityManager cm, Network next, boolean connected) {
        try {
            updateEpisode(c, cm, next);
            if (!enabled || offered) return;
            long now = SystemClock.elapsedRealtime();
            if (kind == Kind.WIFI && active && connected) {
                offer(c, now, false, "WIFI");
            } else if (kind == Kind.CELLULAR && !active) {
                if (!connected && recoverySince < 0) recoverySince = now;
                if (recoverySince >= 0 && now - recoverySince >= LONG_RECOVERY_MS) prolonged = true;
                if (connected) recoverySince = -1;
                maybeOfferCellular(c, now);
            }
        } catch (RuntimeException ignored) { /* Advice must never disrupt recovery. */ }
    }

    // Reuse existing retry/startup checkpoints, rate-limited to supervisor cadence.
    synchronized void sampleRecovery(Context c, ConnectivityManager cm, UnderlyingNetworkMonitor monitor) {
        try {
            long now = SystemClock.elapsedRealtime();
            if (monitor == null || (lastSample >= 0 && now - lastSample < SAMPLE_MS)) return;
            lastSample = now;
            observe(c, cm, monitor.currentNetwork(), false);
        } catch (RuntimeException ignored) { /* Advisory only. */ }
    }

    synchronized void sampleConnected(Context c, ConnectivityManager cm, UnderlyingNetworkMonitor monitor) {
        try {
            if (monitor != null) observe(c, cm, monitor.currentNetwork(), true);
        } catch (RuntimeException ignored) { /* Advisory only. */ }
    }

    synchronized void failure(Context c, ConnectivityManager cm, UnderlyingNetworkMonitor monitor, boolean byUser) {
        try {
            Network current = monitor.currentNetwork();
            // Do not attribute automatic failures to a different physical network.
            if (!byUser && (!known || !Objects.equals(network, current))) return;
            updateEpisode(c, cm, current);
            if (!enabled || offered || active || kind != Kind.CELLULAR) return;
            long now = SystemClock.elapsedRealtime();
            ArrayDeque<Long> events = byUser ? manual : automatic;
            prune(events, now, byUser ? MANUAL_WINDOW_MS : AUTO_WINDOW_MS);
            events.addLast(now);
            // Only confirmed automatic loss starts a recovery-duration observation.
            if (!byUser && recoverySince < 0) recoverySince = now;
            MBoxEventLog.event(c, byUser ? "MAINTENANCE_MANUAL_RECONNECT" : "MAINTENANCE_AUTO_RECOVERY_FAILURE");
            maybeOfferCellular(c, now);
        } catch (RuntimeException ignored) { /* Advisory only. */ }
    }

    private static void prune(ArrayDeque<Long> events, long now, long window) {
        while (!events.isEmpty() && now - events.peekFirst() > window) events.removeFirst();
    }

    private void maybeOfferCellular(Context c, long now) {
        prune(automatic, now, AUTO_WINDOW_MS);
        prune(manual, now, MANUAL_WINDOW_MS);
        if (prolonged) offer(c, now, true, "LONG_RECOVERY");
        else if (manual.size() >= 2) offer(c, now, true, "MANUAL");
        else if (automatic.size() >= 3) offer(c, now, true, "AUTOMATIC");
    }

    private void offer(Context c, long now, boolean toActive, String reason) {
        if (lastAttempt >= 0 && now - lastAttempt < RETRY_POST_MS) return;
        lastAttempt = now;
        offered = StabilitySettings.notifyOffer(c, false, toActive);
        MBoxEventLog.event(c, "MAINTENANCE_ADVICE_" + reason + (offered ? "_POSTED" : "_NOT_POSTED"));
        if (offered) {
            automatic.clear();
            manual.clear();
        }
    }

    synchronized void reset(Context c) {
        known = false;
        network = null;
        kind = Kind.NONE;
        lastSample = -1;
        clearEpisode(c);
    }
}
