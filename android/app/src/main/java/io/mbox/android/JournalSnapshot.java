package io.mbox.android;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.LinkProperties;
import android.os.Build;
import android.os.PowerManager;
import java.time.Instant;

final class JournalSnapshot {
    private JournalSnapshot() {}

    static String kind(ConnectivityManager cm, Network network) {
        try {
            NetworkCapabilities caps = network == null ? null : cm.getNetworkCapabilities(network);
            if (caps == null || caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)) return "OTHER";
            if (caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) return "WIFI";
            if (caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)) return "MOBILE";
        } catch (RuntimeException ignored) { }
        return "OTHER";
    }

    private static String device(String s) {
        return s == null ? "unknown" : s.replaceAll("[^a-zA-Z0-9._ +()-]", "_");
    }

    static String errorCode(String error) {
        if (error == null || error.isEmpty()) return "none";
        if (error.contains("QUIC is not configured")) return "QUIC_NOT_CONFIGURED";
        if (error.contains("timed out") || error.contains("deadline")) return "TIMEOUT";
        if (error.contains("profile") || error.contains("Профиль")) return "PROFILE";
        if (error.contains("network")) return "NETWORK";
        if (error.contains("core")) return "CORE";
        if (error.contains("TUN")) return "TUN";
        return "OTHER";
    }

    static String capture(Context app, long lost) throws Exception {
        PackageInfo info = app.getPackageManager().getPackageInfo(app.getPackageName(), 0);
        String phase = MBoxVpnService.getConnectionPhase();
        if (phase.startsWith("VPN failed closed")) phase = "VPN failed closed";
        StringBuilder text = new StringBuilder("APPLICATION\nUTC=").append(Instant.now())
                .append("\nVersion=").append(info.versionName).append(" code=").append(info.getLongVersionCode())
                .append("\nManufacturer=").append(device(Build.MANUFACTURER))
                .append("\nModel=").append(device(Build.MODEL)).append("\nAndroid=").append(device(Build.VERSION.RELEASE))
                .append(" API=").append(Build.VERSION.SDK_INT).append("\nBuild=").append(device(Build.ID))
                .append("\nOne UI=unavailable via public SDK\n\nVPN")
                .append("\nState=").append(MBoxVpnService.getState()).append(" paused=").append(MBoxVpnService.paused())
                .append("\nProtocol=").append(MBoxVpnService.getActiveProtocol())
                .append("\nVerified transport=").append(MBoxVpnService.getState() == MBoxVpnService.State.CONNECTED
                        ? MBoxVpnService.getActiveTransport() : "none")
                .append("\nPolicy=").append(TransportSettings.summary(app))
                .append("\nRunning policy=").append(MBoxVpnService.runningPolicy())
                .append("\nMaintenance=").append(StabilitySettings.active(app) ? "Active" : "Passive")
                .append("\nGrace min=").append(MBoxVpnService.recoveryGraceMinutes(app))
                .append("\nPhase=").append(phase)
                .append("\nLast error=").append(MBoxVpnService.lastFailure)
                .append("\nAttempts=").append(MBoxVpnService.getConnectionAttempts())
                .append(" recoveries=").append(MBoxVpnService.getRecoveryAttempts())
                .append(" connected_s=").append(MBoxVpnService.getConnectedForSeconds())
                .append("\n\nNETWORK\n");
        try {
            ConnectivityManager cm = app.getSystemService(ConnectivityManager.class);
            Network n = UnderlyingNetworkMonitor.selectPreferredNetwork(cm, null);
            LinkProperties props = n == null ? null : cm.getLinkProperties(n);
            text.append("Physical=").append(kind(cm, n)).append(" available=").append(n != null);
            if (props != null) {
                text.append("\nIPv4 default=").append(props.getRoutes().stream().anyMatch(r ->
                        r.isDefaultRoute() && r.getDestination().getAddress() instanceof java.net.Inet4Address));
                text.append(" IPv6 default=").append(props.getRoutes().stream().anyMatch(r ->
                        r.isDefaultRoute() && r.getDestination().getAddress() instanceof java.net.Inet6Address));
            }
            PowerManager pm = app.getSystemService(PowerManager.class);
            text.append("\nScreen interactive=").append(pm.isInteractive()).append(" Doze=").append(pm.isDeviceIdleMode());
            text.append("\nLockdown=").append(MBoxVpnService.hasUpdateService() ? MBoxVpnService.updateLockdownEnabled() : "unknown");
        } catch (RuntimeException ignored) { text.append("\nSome platform details unavailable"); }
        try {
            text.append(SupportDetails.extra(app));
        } catch (RuntimeException ignored) { text.append("\nNotification details unavailable"); }
        return text.append("\n\nCORE\nQUIC DATAGRAM=").append(MBoxVpnService.getDatagramState())
                .append('\n').append(MBoxVpnService.getCoreDiagnostics())
                .append("\n\nEVENT JOURNAL\nQueue drops this process=").append(lost).append('\n').toString();
    }
}
