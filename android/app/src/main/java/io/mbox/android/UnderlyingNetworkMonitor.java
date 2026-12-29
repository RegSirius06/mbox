package io.mbox.android;

import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.NetworkRequest;
import android.os.Handler;
import android.os.Looper;

/**
 * Tracks the preferred physical Internet network beneath MBox.
 *
 * This deliberately ignores VPN networks. A default-network callback is not
 * suitable here because establishing our own VpnService can itself change the
 * process-visible default network and create a self-triggered reconnect loop.
 */
final class UnderlyingNetworkMonitor implements AutoCloseable {
    private static final long DEBOUNCE_MS = 250L;
    interface Listener {
        void onUnderlyingNetworkChanged(Network previous, Network current, boolean suspended);
    }

    private final ConnectivityManager connectivityManager;
    private final Listener listener;
    private final ConnectivityManager.NetworkCallback callback;
    private final Handler handler;
    private final Runnable reconcileTask;
    private volatile Network current;
    private boolean suspended, scheduled;
    private volatile boolean closed;

    UnderlyingNetworkMonitor(ConnectivityManager connectivityManager, Listener listener) {
        this.connectivityManager = connectivityManager;
        this.listener = listener;
        this.handler = new Handler(Looper.getMainLooper());
        this.reconcileTask = this::reconcile;
        this.current = selectPreferredNetwork();
        this.callback = new ConnectivityManager.NetworkCallback() {
            @Override
            public void onAvailable(Network network) {
                scheduleReconcile();
            }

            @Override
            public void onLost(Network network) {
                scheduleReconcile();
            }

            @Override
            public void onCapabilitiesChanged(Network network, NetworkCapabilities capabilities) {
                scheduleReconcile();
            }
        };

        NetworkRequest request = new NetworkRequest.Builder()
                .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                .addCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)
                .build();
        connectivityManager.registerNetworkCallback(request, callback);
    }

    synchronized Network currentNetwork() {
        // A fresh read must never consume the pending handover. Only reconcile()
        // publishes the callback baseline, even if a probe observes it first.
        return closed ? null : selectPreferredNetwork();
    }

    synchronized Network awaitUsableNetwork() throws InterruptedException {
        while (!closed) {
            Network selected = selectPreferredNetwork();
            if (selected != null) {
                return selected;
            }
            wait();
        }
        return null;
    }

    /** Lab-only bounded event wait in awake time; no periodic network polling. */
    synchronized Network awaitUsableNetwork(long timeoutMs) throws InterruptedException {
        long deadline = android.os.SystemClock.uptimeMillis() + Math.max(1L, timeoutMs);
        while (!closed) {
            Network selected = selectPreferredNetwork();
            if (selected != null) return selected;
            long left = deadline - android.os.SystemClock.uptimeMillis();
            if (left <= 0) return null;
            wait(left);
        }
        return null;
    }

    private synchronized void scheduleReconcile() {
        // Coalesce bursts without postponing reconciliation forever.
        if (closed || scheduled) return;
        scheduled = true;
        handler.postDelayed(reconcileTask, DEBOUNCE_MS);
    }

    private void reconcile() {
        Network previous;
        Network selected;
        boolean notifyListener, paused;
        synchronized (this) {
            scheduled = false;
            if (closed) {
                return;
            }
            selected = selectPreferredNetwork();
            previous = current;
            // A suspended network retains its addresses. Keep its identity for
            // the live core, but do not offer it to new connections or probes.
            paused = selected == null && currentSuspended();
            if (paused) selected = previous;
            if (sameNetwork(previous, selected) && paused == suspended) {
                if (selected != null) {
                    notifyAll();
                }
                return;
            }
            suspended = paused;
            current = selected;
            notifyAll();

            // Initial discovery is baseline state, not a handover.
            notifyListener = !(previous == null && selected != null);
        }
        if (notifyListener) {
            listener.onUnderlyingNetworkChanged(previous, selected, paused);
        }
    }

    private Network selectPreferredNetwork() {
        return selectPreferredNetwork(connectivityManager, current);
    }

    // One-shot reads for the updater reuse the carrier selection without a new callback.
    static Network selectPreferredNetwork(ConnectivityManager connectivityManager, Network current) {
        if (connectivityManager == null) return null;
        Network active = connectivityManager.getActiveNetwork();
        if (isUsablePhysicalNetwork(connectivityManager, active)) {
            return active;
        }

        Network best = null;
        int bestScore = Integer.MIN_VALUE;
        for (Network candidate : connectivityManager.getAllNetworks()) {
            NetworkCapabilities capabilities = connectivityManager.getNetworkCapabilities(candidate);
            if (!isUsablePhysicalCapabilities(capabilities)) {
                continue;
            }
            int score = score(capabilities);
            if (candidate.equals(current)) {
                score += 5; // avoid churn when two candidates are otherwise equivalent
            }
            if (score > bestScore) {
                best = candidate;
                bestScore = score;
            }
        }
        return best;
    }

    static boolean isUsablePhysicalNetwork(ConnectivityManager connectivityManager, Network network) {
        if (connectivityManager == null || network == null) {
            return false;
        }
        return isUsablePhysicalCapabilities(connectivityManager.getNetworkCapabilities(network));
    }

    private static boolean isUsablePhysicalCapabilities(NetworkCapabilities capabilities) {
        return physicalInternet(capabilities)
                && capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_SUSPENDED);
    }

    synchronized boolean currentSuspended() {
        if (closed || current == null) return false;
        NetworkCapabilities caps = connectivityManager.getNetworkCapabilities(current);
        return physicalInternet(caps) && !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_SUSPENDED);
    }

    private static boolean physicalInternet(NetworkCapabilities capabilities) {
        return capabilities != null
                && capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                && capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)
                && !capabilities.hasTransport(NetworkCapabilities.TRANSPORT_VPN);
    }

    private static int score(NetworkCapabilities capabilities) {
        int score = 0;
        if (capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)) {
            score += 1000;
        }
        if (capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)) {
            score += 100;
        }
        if (capabilities.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)) {
            score += 40;
        } else if (capabilities.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) {
            score += 30;
        } else if (capabilities.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)) {
            score += 20;
        }
        return score;
    }

    private static boolean sameNetwork(Network a, Network b) {
        return a == b || (a != null && a.equals(b));
    }

    @Override
    public synchronized void close() {
        if (closed) {
            return;
        }
        closed = true;
        handler.removeCallbacks(reconcileTask);
        notifyAll();
        try {
            connectivityManager.unregisterNetworkCallback(callback);
        } catch (RuntimeException ignored) {
            // Callback may already have been unregistered during service teardown.
        }
    }
}
