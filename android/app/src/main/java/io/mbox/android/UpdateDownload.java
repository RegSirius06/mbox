package io.mbox.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.net.Network;
import android.net.Uri;
import android.os.SystemClock;
import android.provider.Settings;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.URL;
import java.net.Proxy;
import java.security.MessageDigest;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.net.ssl.HttpsURLConnection;

/** One explicit physical-network download at a time; no service or background retry. */
final class UpdateDownload {
    private static final long DEADLINE_MS = 15 * 60_000L;
    private static final AtomicBoolean busy = new AtomicBoolean();
    private static volatile boolean cancelled;
    private static volatile Snapshot snapshot = new Snapshot("", "", 0, 0);
    static final class Snapshot {
        final String tag, state;
        final long received, total;
        Snapshot(String tag, String state, long received, long total) {
            this.tag = tag; this.state = state; this.received = received; this.total = total;
        }
    }
    static Snapshot snapshot() { return snapshot; }
    static boolean busy() { return busy.get(); }
    static boolean resetForTest() {
        if (busy.get()) return false;
        snapshot = new Snapshot("", "", 0, 0);
        return true;
    }
    static void cancel() { cancelled = true; }
    static File file(Context c) { return new File(c.getCacheDir(), "mbox-update.apk"); }
    static void start(Context context, ReleaseUpdates.Offer requested) {
        if (!ReleaseUpdates.production(context) || requested == null || !requested.downloadable()) return;
        ReleaseUpdates.Offer offer = ReleaseUpdates.available(context);
        if (offer == null || !offer.tag.equals(requested.tag) || !offer.downloadable()) return;
        if (!busy.compareAndSet(false, true)) return;
        boolean diagnostic = UpdateTest.ENABLED && UpdateTest.isOffer(offer);
        cancelled = false;
        snapshot = new Snapshot(offer.tag, "downloading", 0, offer.size);
        Context app = context.getApplicationContext();
        new Thread(() -> {
            File tmp = new File(app.getCacheDir(), "mbox-update-part.apk");
            File apk = file(app);
            try {
                app.revokeUriPermission(UpdateApkProvider.uri(app), Intent.FLAG_GRANT_READ_URI_PERMISSION);
                if (apk.exists() && !apk.delete()) throw new IllegalStateException("old APK");
                Network network = ReleaseUpdates.updateNetwork(app);
                if (network == null) {
                    snapshot = new Snapshot(offer.tag, MBoxVpnService.updateLockdownEnabled()
                            ? "lockdown" : "no_network", 0, offer.size);
                    return;
                }
                download(network, offer, tmp, app);
                if (!verify(app, tmp, offer.tag, diagnostic)) {
                    if (UpdateTest.ENABLED) {
                        if (cancelled) throw new IllegalStateException("cancelled");
                        snapshot = new Snapshot(offer.tag, "test_downgrade", offer.size, offer.size);
                        MBoxEventLog.event(app, "UPDATE_TEST_DOWNGRADE_BLOCKED");
                        return; // finally deletes the verified but non-installable APK
                    }
                    throw new SecurityException("Wrong APK identity/version");
                }
                if (cancelled || !tmp.renameTo(apk)) throw new IllegalStateException("cancelled or rename");
                snapshot = new Snapshot(offer.tag, "ready", offer.size, offer.size);
            } catch (Exception failure) {
                apk.delete();
                snapshot = new Snapshot(offer.tag, cancelled ? "cancelled" : "error", 0, offer.size);
            } finally { tmp.delete(); busy.set(false); }
        }, "MBox-update-download").start();
    }

    private static void download(Network network, ReleaseUpdates.Offer offer, File tmp, Context c) throws Exception {
        URL url = new URL(offer.url());
        long deadline = SystemClock.elapsedRealtime() + DEADLINE_MS;
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        for (int redirects = 0; redirects <= 5; redirects++) {
            if (!ReleaseVersion.allowedDownload(url) || cancelled || !ReleaseUpdates.networkUsable(c, network))
                throw new IllegalStateException("Download network or URL rejected");
            HttpsURLConnection request = (HttpsURLConnection) network.openConnection(url, Proxy.NO_PROXY);
            try {
                request.setInstanceFollowRedirects(false);
                request.setConnectTimeout(10_000);
                request.setReadTimeout(15_000);
                request.setRequestProperty("Accept-Encoding", "identity");
                request.setRequestProperty("User-Agent", "MBox-Android-update");
                int status = request.getResponseCode();
                if (status == 301 || status == 302 || status == 303 || status == 307 || status == 308) {
                    String location = request.getHeaderField("Location");
                    if (location == null) throw new IllegalStateException("No redirect target");
                    url = new URL(url, location);
                    continue;
                }
                if (status != 200) throw new IllegalStateException("Download failed");
                long length = request.getContentLengthLong();
                if (length >= 0 && length != offer.size) throw new IllegalStateException("APK size mismatch");
                try (InputStream in = request.getInputStream(); FileOutputStream out = new FileOutputStream(tmp)) {
                    byte[] buf = new byte[32 * 1024]; long received = 0; int n;
                    while ((n = in.read(buf)) != -1) {
                        if (cancelled || !ReleaseUpdates.networkUsable(c, network)
                                || SystemClock.elapsedRealtime() > deadline || received + n > offer.size)
                            throw new IllegalStateException("Download interrupted or too large");
                        out.write(buf, 0, n); sha.update(buf, 0, n); received += n;
                        snapshot = new Snapshot(offer.tag, "downloading", received, offer.size);
                    }
                    if (received != offer.size || cancelled) throw new IllegalStateException("Incomplete APK");
                    out.getFD().sync();
                }
                StringBuilder hex = new StringBuilder("sha256:");
                for (byte b : sha.digest()) hex.append(String.format(Locale.ROOT, "%02x", b & 255));
                if (!offer.digest.equalsIgnoreCase(hex.toString())) throw new SecurityException("APK digest mismatch");
                return;
            } finally { request.disconnect(); }
        }
        throw new IllegalStateException("Too many redirects");
    }

    private static boolean verify(Context c, File apk, String tag, boolean diagnostic) throws Exception {
        PackageManager pm = c.getPackageManager();
        PackageInfo installed = pm.getPackageInfo(c.getPackageName(), PackageManager.GET_SIGNING_CERTIFICATES);
        PackageInfo candidate = pm.getPackageArchiveInfo(apk.getAbsolutePath(), PackageManager.GET_SIGNING_CERTIFICATES);
        if (candidate == null || !c.getPackageName().equals(candidate.packageName)
                || !ReleaseVersion.name(tag).equals(candidate.versionName)
                || candidate.signingInfo == null || installed.signingInfo == null
                || candidate.applicationInfo == null
                || (candidate.applicationInfo.flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0)
            throw new SecurityException("Wrong APK identity/version");
        Signature[] a = installed.signingInfo.getApkContentsSigners();
        Signature[] b = candidate.signingInfo.getApkContentsSigners();
        if (a == null || b == null || a.length != 1 || b.length != 1 || !a[0].equals(b[0]))
            throw new SecurityException("Wrong APK signer");
        boolean upgrade = ReleaseVersion.newer(candidate.versionName, installed.versionName)
                && candidate.getLongVersionCode() > installed.getLongVersionCode();
        if (!upgrade && !diagnostic) throw new SecurityException("Wrong APK identity/version");
        return upgrade;
    }

    static void install(Activity a, ReleaseUpdates.Offer offer) {
        Snapshot s = snapshot;
        if (!"ready".equals(s.state) || !s.tag.equals(offer.tag) || busy.get() || !file(a).isFile()) return;
        if (!a.getPackageManager().canRequestPackageInstalls()) {
            a.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                    Uri.parse("package:" + a.getPackageName())));
            return;
        }
        // Only a user click reaches the system package installer; it independently verifies the signature.
        Uri uri = UpdateApkProvider.uri(a);
        Intent intent = new Intent(Intent.ACTION_VIEW).setDataAndType(uri, "application/vnd.android.package-archive")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        intent.setClipData(android.content.ClipData.newRawUri("MBox APK", uri));
        a.startActivity(intent);
    }
    private UpdateDownload() {}
}
