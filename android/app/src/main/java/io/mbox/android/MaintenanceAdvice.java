package io.mbox.android;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.os.SystemClock;

import java.util.ArrayDeque;
import java.util.Objects;

/** Recommendations only. This class never starts, stops or changes a VPN. */
final class MaintenanceAdvice {
    enum Kind { NONE, WIFI, CELLULAR, OTHER }
    static final long WIFI_DELAY_MS = 180_000L;
    static final long AUTO_WINDOW_MS = 300_000L;
    static final long MANUAL_WINDOW_MS = 600_000L;
    private final ArrayDeque<Long> automatic = new ArrayDeque<>(), manual = new ArrayDeque<>();
    private Network network;
    private Kind kind = Kind.NONE;
    private boolean known, active, offered;
    private long since;

    private static Kind kind(ConnectivityManager cm, Network network) {
        if (cm == null || network == null) return Kind.NONE;
        NetworkCapabilities caps;
        try { caps = cm.getNetworkCapabilities(network); }
        catch (RuntimeException ignored) { return Kind.NONE; }
        if (caps == null || caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN) ||
                !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN) ||
                !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)) return Kind.NONE;
        if (caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) return Kind.WIFI;
        if (caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)) return Kind.CELLULAR;
        return Kind.OTHER;
    }

    // Called by the existing supervisor and physical-network callback. No new
    // timer, wake lock, periodic network request, or external push service.
    synchronized void observe(Context c, ConnectivityManager cm, Network next, boolean connected) {
        Kind nextKind = kind(cm,next);
        boolean nextActive = StabilitySettings.active(c);
        long now = SystemClock.elapsedRealtime();
        if (!known || kind != nextKind || !Objects.equals(network,next)) {
            MBoxEventLog.event(c,"UNDERLYING_" + nextKind.name());
            network = next;
            kind = nextKind;
            since = now;
            offered = false;
            automatic.clear();
            manual.clear();
            StabilitySettings.cancelOffer(c);
        } else if (active != nextActive) {
            offered = false;
            automatic.clear();
            manual.clear();
            StabilitySettings.cancelOffer(c);
        }
        known = true;
        active = nextActive;
        if (connected && active && kind == Kind.WIFI && now-since >= WIFI_DELAY_MS &&
                !offered && StabilitySettings.recommendations(c)) {
            offered = true;
            StabilitySettings.notifyOffer(c,false,false);
        }
    }

    // Called only for a new recovery episode from CONNECTED, not for individual
    // OPEN retries, planned switches, repeated taps during recovery, or handovers.
    synchronized void failure(Context c, ConnectivityManager cm, Network current, boolean byUser) {
        // If Android has already selected a different network, this event can
        // be a handover rather than a failure on the currently observed network.
        if (!known || !Objects.equals(network,current) || kind(cm,current) != Kind.CELLULAR) return;
        observe(c,cm,current,false);
        if (kind != Kind.CELLULAR || active || offered || !StabilitySettings.recommendations(c)) return;
        long now = SystemClock.elapsedRealtime();
        ArrayDeque<Long> events = byUser ? manual : automatic;
        long window = byUser ? MANUAL_WINDOW_MS : AUTO_WINDOW_MS;
        while (!events.isEmpty() && now-events.peekFirst() > window) events.removeFirst();
        events.addLast(now);
        if (events.size() >= (byUser ? 2 : 3)) {
            offered = true;
            automatic.clear();
            manual.clear();
            StabilitySettings.notifyOffer(c,false,true);
        }
    }

    synchronized void reset(Context c) {
        known = false;
        network = null;
        kind = Kind.NONE;
        offered = false;
        automatic.clear();
        manual.clear();
        StabilitySettings.cancelOffer(c);
    }
}
