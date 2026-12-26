package io.mbox.android;

import android.content.Context;
import hev.htproxy.TProxyService;
import android.content.pm.PackageManager;
import android.net.ConnectivityManager;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructPollfd;
import java.io.Closeable;
import java.io.FileDescriptor;
import java.io.IOException;

/** Packet-preserving local pair between Android's TUN and the existing HEV fd API. */
final class TrafficBridge implements Closeable {
    private static volatile Route active;
    private static final class Route {
        final String path, network;
        Route(String p, String n) { path=p; network=n; }
    }
    static void route(String path, String network) {
        Route prior = active;
        if (path.isEmpty()) active = null;
        else if (prior == null || !path.equals(prior.path) || !network.equals(prior.network))
            active = new Route(path, network);
    }

    private final FileDescriptor tun, endpoint = new FileDescriptor();
    private final ParcelFileDescriptor hev;
    private final ParcelFileDescriptor[] wake;
    private final PacketMeter meter;
    private final Thread worker;
    private volatile boolean closed;
    private Route sample;
    private final PacketMeter.Sink sink = (app, down, bytes) ->
            TrafficStore.record(app, sample.path, sample.network, down, bytes);

    static TrafficBridge start(Context service, ParcelFileDescriptor tun, TrafficBridge bridge) throws Exception {
        java.io.File config = AppRuntime.writeHevConfig(service);
        if (bridge != null && !bridge.alive()) {
            if (TProxyService.TProxyIsRunning()) TProxyService.TProxyStopService();
            bridge.close();
            bridge = null;
        }
        if (bridge == null) bridge = new TrafficBridge(service, tun);
        try {
            if (!TProxyService.TProxyIsRunning() &&
                    !TProxyService.TProxyStartService(config.getAbsolutePath(), bridge.hevFd()))
                throw new IOException("HEV tun2socks не запустился; TUN оставлен fail-closed");
            return bridge;
        } catch (Throwable failure) {
            bridge.close();
            throw failure;
        }
    }

    private TrafficBridge(Context service, ParcelFileDescriptor vpn) throws Exception {
        tun = vpn.getFileDescriptor();
        Context c = service.getApplicationContext();
        ConnectivityManager cm = c.getSystemService(ConnectivityManager.class);
        PackageManager pm = c.getPackageManager();
        meter = new PacketMeter((protocol, local, remote) -> {
            int uid = cm.getConnectionOwnerUid(protocol, local, remote);
            if (uid == android.os.Process.myUid()) return PacketMeter.INTERNAL;
            if (uid < 0) return PacketMeter.UNKNOWN;
            String[] names = pm.getPackagesForUid(uid);
            if (names == null || names.length != 1) return PacketMeter.UNKNOWN;
            // Package visibility can hide another member of a shared UID.
            try {
                android.content.pm.PackageInfo info = pm.getPackageInfo(names[0], 0);
                if (info.sharedUserId == null && info.applicationInfo != null && info.applicationInfo.uid == uid)
                    return names[0];
            } catch (PackageManager.NameNotFoundException ignored) { }
            return PacketMeter.UNKNOWN;
        });
        FileDescriptor pair = new FileDescriptor();
        Os.socketpair(OsConstants.AF_UNIX, OsConstants.SOCK_DGRAM | OsConstants.SOCK_NONBLOCK, 0, endpoint, pair);
        try {
            hev = ParcelFileDescriptor.dup(pair);
            try { wake = ParcelFileDescriptor.createPipe(); }
            catch (IOException failure) { hev.close(); throw failure; }
        } catch (Exception failure) {
            Os.close(endpoint);
            throw failure;
        } finally { Os.close(pair); }
        worker = new Thread(() -> run(c), "MBox-TUN");
        worker.start();
    }

    int hevFd() { return hev.getFd(); }
    boolean alive() { return worker.isAlive() && !closed; }

    private static StructPollfd readable(FileDescriptor fd) {
        StructPollfd p = new StructPollfd();
        p.fd = fd; p.events = (short)OsConstants.POLLIN;
        return p;
    }

    private void run(Context c) {
        StructPollfd[] fds = {readable(tun), readable(endpoint), readable(wake[0].getFileDescriptor())};
        // Keep one datagram per direction across EAGAIN. Never block the
        // reverse direction while a busy TUN/HEV is applying back pressure.
        byte[][] packets = {new byte[65535], new byte[65535]};
        int[] pending = new int[2];
        Route[] accepted = new Route[2];
        try {
            while (!closed) {
                for (int i=0; i<2; i++) {
                    fds[i].events = (short)((pending[i]==0 ? OsConstants.POLLIN : 0)
                            | (pending[1-i]>0 ? OsConstants.POLLOUT : 0));
                }
                try { Os.poll(fds, -1); }
                catch (ErrnoException e) { if (e.errno == OsConstants.EINTR) continue; throw e; }
                if (closed || fds[2].revents != 0) break;
                for (int i=0; i<2; i++) {
                    if ((fds[i].revents & (OsConstants.POLLERR | OsConstants.POLLHUP | OsConstants.POLLNVAL)) != 0)
                        throw new IOException("TUN unavailable");
                    byte[] packet = packets[i];
                    try {
                        if (pending[i] == 0) {
                            if ((fds[i].revents & OsConstants.POLLIN) == 0) continue;
                            pending[i] = Os.read(fds[i].fd, packet, 0, packet.length);
                            if (pending[i] <= 0) return;
                            accepted[i] = active;
                        } else if ((fds[1-i].revents & OsConstants.POLLOUT) == 0) continue;
                        if (MBoxVpnService.paused()) { pending[i]=0; meter.reset(); continue; }
                        int n = pending[i];
                        if (Os.write(fds[1-i].fd, packet, 0, n) != n) throw new IOException("Short TUN write");
                        pending[i] = 0;
                        if (accepted[i] != null && accepted[i] == active) {
                            sample = accepted[i];
                            try { meter.accept(packet, n, i == 1, SystemClock.elapsedRealtime(), sink); }
                            catch (RuntimeException unavailable) { meter.reset(); }
                        }
                    } catch (ErrnoException e) {
                        if (e.errno != OsConstants.EAGAIN && e.errno != OsConstants.EINTR) throw e;
                    }
                }
            }
        } catch (Exception failure) {
            if (!closed) MBoxEventLog.event(c, "APP_TUN_IO_FAILURE");
        } finally { meter.reset(); }
    }

    @Override public void close() {
        closed = true;
        for (ParcelFileDescriptor fd : new ParcelFileDescriptor[]{wake[1],wake[0],hev}) {
            try { fd.close(); } catch (IOException ignored) { }
        }
        try { Os.close(endpoint); } catch (ErrnoException ignored) { }
    }
}
