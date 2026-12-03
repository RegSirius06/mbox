package io.mbox.android;

import android.app.NotificationManager;
import android.app.Activity;
import android.app.AlertDialog;
import android.widget.Toast;
import android.content.Context;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.net.Network;
import android.os.SystemClock;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.URL;
import java.net.Proxy;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.ArrayList;
import javax.net.ssl.HttpsURLConnection;

/** Bounded GitHub release discovery on an explicitly selected physical network. */
final class ReleaseUpdates {
    private static final String API = "https://api.github.com/repos/RegSirius06/mbox/releases";
    private static final String RELEASES = "https://github.com/RegSirius06/mbox/releases";
    private static final String PREFS = "mbox-release-updates";
    private static final long INTERVAL_MS = 6 * 60 * 60 * 1000L;
    private static final long RETRY_MS = 60_000L;
    private static final int MAX_BYTES = 1024 * 1024;
    static final long MAX_APK = 128L * 1024 * 1024;
    private static final AtomicBoolean inFlight = new AtomicBoolean();
    private static long lastAttemptElapsed, lastSuccessElapsed;
    private static int generation;
    private static volatile String installedVersion;
    private static final String NEXT_TEST = "next_test_tag";
    private static final AtomicBoolean testListInFlight = new AtomicBoolean();
    private static volatile TestRun testRun;

    private static final class TestRun {
        volatile Offer offer;
    }

    static boolean isTestOffer(Offer offer) {
        TestRun run = testRun;
        return run != null && offer != null && offer == run.offer;
    }

    static void endTest(Offer offer) {
        if (isTestOffer(offer)) testRun = null;
    }

    private static String tr(Activity a, String en, String ru) {
        return UiLanguage.text(a, en, ru);
    }

    // Explicit developer action only. Reuse the real release parser and physical network.
    static void chooseTest(Activity a) {
        if (!production(a) || UpdateDownload.busy() || !testListInFlight.compareAndSet(false, true)) return;
        new Thread(() -> {
            try {
                Network network = updateNetwork(a);
                if (network == null) throw new IllegalStateException("No update network");
                JSONArray releases = new JSONArray(get(a, network, API + "?per_page=30", false));
                ArrayList<Offer> offers = new ArrayList<>();
                ArrayList<String> labels = new ArrayList<>();
                for (int i = 0; i < releases.length(); i++) {
                    Offer offer = parse(releases.optJSONObject(i));
                    if (offer == null) continue;
                    offers.add(offer);
                    labels.add(offer.tag + (offer.downloadable() ? "" : tr(a, " (APK/SHA-256 unavailable)", " (нет APK/SHA-256)")));
                }
                a.runOnUiThread(() -> {
                    if (a.isFinishing() || a.isDestroyed()) return;
                    if (offers.isEmpty()) {
                        Toast.makeText(a, tr(a, "No releases found", "Релизы не найдены"), Toast.LENGTH_LONG).show();
                        return;
                    }
                    new AlertDialog.Builder(a, R.style.MBoxDialog)
                            .setTitle(tr(a, "Test update on next launch", "Тест обновления при следующем запуске"))
                            .setItems(labels.toArray(new String[0]), (dialog, index) -> {
                                if (UpdateDownload.busy()) return;
                                if (!prefs(a).edit().putString(NEXT_TEST, offers.get(index).tag).commit()) {
                                    Toast.makeText(a, tr(a, "Unable to save test", "Не удалось сохранить тест"), Toast.LENGTH_LONG).show();
                                    return;
                                }
                                a.finishAndRemoveTask();
                            })
                            .setNegativeButton(tr(a, "Cancel", "Отмена"), null).show();
                });
            } catch (Exception failure) {
                a.runOnUiThread(() -> {
                    if (!a.isFinishing() && !a.isDestroyed())
                        Toast.makeText(a, tr(a, "Release discovery failed: check network and Lockdown", "Не удалось получить релизы: проверьте сеть и Lockdown"), Toast.LENGTH_LONG).show();
                });
            } finally { testListInFlight.set(false); }
        }, "MBox-update-test-list").start();
    }

    // Consume the persisted tag before requesting metadata. Never persist a simulated offer.
    static void beginTest(Activity a) {
        testRun = null;
        if (!production(a)) return;
        SharedPreferences p = prefs(a);
        String tag = p.getString(NEXT_TEST, "");
        if (tag.isEmpty() || !p.edit().remove(NEXT_TEST).commit() || !ReleaseVersion.valid(tag)) return;
        TestRun run = new TestRun();
        testRun = run;
        Context app = a.getApplicationContext();
        new Thread(() -> {
            try {
                Network network = updateNetwork(app);
                if (network == null) throw new IllegalStateException("No update network");
                Offer offer = parse(new JSONObject(get(app, network, API + "/tags/" + tag, false)));
                if (offer == null || !tag.equals(offer.tag) || !networkUsable(app, network))
                    throw new IllegalStateException("Invalid release metadata");
                if (testRun == run) {
                    if (!UpdateDownload.resetForTest()) throw new IllegalStateException("Download busy");
                    run.offer = offer;
                    MBoxEventLog.event(app, "UPDATE_TEST_OFFER");
                }
            } catch (Exception failure) {
                if (testRun != run) return;
                testRun = null;
                MBoxEventLog.event(app, "UPDATE_TEST_DISCOVERY_FAILED");
                a.runOnUiThread(() -> {
                    if (!a.isFinishing() && !a.isDestroyed())
                        Toast.makeText(a, tr(a, "Update test failed: check network and Lockdown", "Тест обновления не удался: проверьте сеть и Lockdown"), Toast.LENGTH_LONG).show();
                });
            }
        }, "MBox-update-test").start();
    }

    static final class Offer {
        final String tag, digest;
        final long size;
        Offer(String tag, long size, String digest) {
            this.tag = tag; this.size = size; this.digest = digest;
        }
        String asset() { return "MBox-" + ReleaseVersion.name(tag) + "-android-arm64.apk"; }
        String url() { return RELEASES + "/download/" + tag + "/" + asset(); }
        boolean downloadable() { return size > 0 && size <= MAX_APK && digest.matches("sha256:[0-9a-fA-F]{64}"); }
    }

    static String releasesUrl() { return RELEASES; }
    static boolean production(Context c) { return "io.mbox.android".equals(c.getPackageName()); }
    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE); }
    static boolean beta(Context c) { return prefs(c).getBoolean("include_beta", false); }
    static synchronized void setBeta(Context c, boolean value) {
        if (value == beta(c)) return;
        prefs(c).edit().putBoolean("include_beta", value).apply();
        generation++;
        lastAttemptElapsed = lastSuccessElapsed = 0;
        maybeCheck(c);
    }
    private static String key(boolean beta) { return beta ? "beta_" : "stable_"; }
    static String current(Context c) throws Exception {
        String version = installedVersion;
        if (version == null) installedVersion = version = c.getPackageManager().getPackageInfo(c.getPackageName(), 0).versionName;
        return version;
    }
    static Offer available(Context c) {
        if (!production(c)) return null;
        TestRun run = testRun;
        if (run != null) return run.offer;
        SharedPreferences p = prefs(c);
        String k = key(beta(c));
        String tag = p.getString(k + "tag", "");
        try {
            if (!ReleaseVersion.newer(tag, current(c))) return null;
            return new Offer(tag, p.getLong(k + "size", 0), p.getString(k + "digest", ""));
        } catch (Exception invalid) { return null; }
    }

    // Cancel legacy system update notification on upgrade, not VPN notifications.
    static void dismiss(Context context) {
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        if (manager != null) manager.cancel(1043);
    }

    // Only the fixed GitHub updater endpoints use this exception to the tunnel.
    // Android still enforces its own network policy; never change process routing.
    static Network updateNetwork(Context c) {
        if (MBoxVpnService.updateLockdownEnabled()) return null;
        ConnectivityManager manager = c.getSystemService(ConnectivityManager.class);
        if (manager == null) return null;
        // Before our VPN service starts, never override another VPN or a blocked default route.
        if (!MBoxVpnService.hasUpdateService()) {
            Network active = manager.getActiveNetwork();
            return UnderlyingNetworkMonitor.isUsablePhysicalNetwork(manager, active) ? active : null;
        }
        return UnderlyingNetworkMonitor.selectPreferredNetwork(manager, null);
    }

    static boolean networkUsable(Context c, Network network) {
        if (MBoxVpnService.updateLockdownEnabled()) return false;
        ConnectivityManager manager = c.getSystemService(ConnectivityManager.class);
        return UnderlyingNetworkMonitor.isUsablePhysicalNetwork(manager, network)
                && (MBoxVpnService.hasUpdateService() || network.equals(manager.getActiveNetwork()));
    }

    /** Called on Activity resume/refresh and verified connection. No extra timer. */
    static synchronized void maybeCheck(Context context) {
        if ("io.mbox.android.lab".equals(context.getPackageName()) || !production(context)) return;
        long now = SystemClock.elapsedRealtime();
        long interval = lastSuccessElapsed >= lastAttemptElapsed && lastSuccessElapsed != 0
                ? INTERVAL_MS : RETRY_MS;
        if (lastAttemptElapsed != 0 && now - lastAttemptElapsed < interval) return;
        if (!inFlight.compareAndSet(false, true)) return;
        lastAttemptElapsed = now;
        Context app = context.getApplicationContext();
        int startedGeneration = generation;
        new Thread(() -> {
            try {
                check(app, startedGeneration);
            } catch (Exception ignored) { /* Network failure retains previous successful discovery. */ }
            finally { inFlight.set(false); }
        }, "MBox-release-check").start();
    }

    private static void check(Context c, int startedGeneration) throws Exception {
        Network network = updateNetwork(c);
        if (network == null) return;
        // /latest gives the stable release even when many prereleases precede it.
        String stableBody = get(c, network, API + "/latest", true);
        Offer stable = stableBody == null ? null : parse(new JSONObject(stableBody));
        if (stableBody != null && (stable == null || !ReleaseVersion.stable(stable.tag)))
            throw new IllegalStateException("Unsupported stable release metadata");
        Offer newest = stable;
        JSONArray releases = new JSONArray(get(c, network, API + "?per_page=30", false));
        for (int i = 0; i < releases.length(); i++) {
            Offer r = parse(releases.optJSONObject(i));
            if (r == null) continue;
            if (ReleaseVersion.stable(r.tag) && (stable == null || ReleaseVersion.newer(r.tag, stable.tag))) stable = r;
            if (newest == null || ReleaseVersion.newer(r.tag, newest.tag)) newest = r;
        }
        String current = current(c);
        synchronized (ReleaseUpdates.class) {
            if (startedGeneration != generation || !networkUsable(c, network)) return;
            SharedPreferences.Editor e = prefs(c).edit();
            store(e, false, current, stable, newest);
            store(e, true, current, stable, newest);
            e.apply();
            lastSuccessElapsed = SystemClock.elapsedRealtime();
        }
    }

    private static void store(SharedPreferences.Editor e, boolean beta, String current, Offer stable, Offer newest) {
        String selected = ReleaseVersion.choose(current, beta, stable == null ? null : stable.tag,
                newest == null ? null : newest.tag);
        Offer offer = selected == null ? null : stable != null && selected.equals(stable.tag) ? stable : newest;
        String k = key(beta);
        e.putString(k + "tag", offer == null ? "" : offer.tag)
                .putLong(k + "size", offer == null ? 0 : offer.size)
                .putString(k + "digest", offer == null ? "" : offer.digest);
    }

    private static Offer parse(JSONObject release) {
        if (release == null || release.optBoolean("draft", true)) return null;
        String tag = release.optString("tag_name", "");
        if (!ReleaseVersion.valid(tag) || release.optBoolean("prerelease", true) == ReleaseVersion.stable(tag)) return null;
        Offer result = new Offer(tag, 0, "");
        JSONArray assets = release.optJSONArray("assets");
        if (assets == null) return result;
        for (int j = 0; j < assets.length(); j++) {
            JSONObject asset = assets.optJSONObject(j);
            if (asset == null || !result.asset().equals(asset.optString("name")) || !"uploaded".equals(asset.optString("state"))) continue;
            if (!result.url().equals(asset.optString("browser_download_url"))) continue;
            long size = asset.optLong("size", 0);
            String digest = asset.optString("digest", "");
            if (!digest.matches("sha256:[0-9a-fA-F]{64}")) digest = "";
            if (size > 0 && size <= MAX_APK) return new Offer(tag, size, digest);
        }
        return result;
    }

    private static String get(Context c, Network network, String url, boolean missingAllowed) throws Exception {
        if (!networkUsable(c, network)) throw new IllegalStateException("Update network unavailable");
        HttpsURLConnection request = (HttpsURLConnection) network.openConnection(new URL(url), Proxy.NO_PROXY);
        try {
            request.setInstanceFollowRedirects(false);
            request.setConnectTimeout(5000);
            request.setReadTimeout(5000);
            request.setRequestProperty("Accept", "application/vnd.github+json");
            request.setRequestProperty("User-Agent", "MBox-Android-release-check");
            int status = request.getResponseCode();
            if (missingAllowed && status == 404) return null;
            if (status != 200) throw new IllegalStateException("Release API unavailable");
            ByteArrayOutputStream body = new ByteArrayOutputStream();
            try (InputStream in = request.getInputStream()) {
                byte[] buffer = new byte[4096]; int count;
                long deadline = SystemClock.elapsedRealtime() + 15_000;
                while ((count = in.read(buffer)) != -1) {
                    if (!networkUsable(c, network) || body.size() + count > MAX_BYTES || SystemClock.elapsedRealtime() > deadline)
                        throw new IllegalStateException("Release API limit exceeded");
                    body.write(buffer, 0, count);
                }
            }
            return new String(body.toByteArray(), StandardCharsets.UTF_8);
        } finally { request.disconnect(); }
    }
    private ReleaseUpdates() {}
}
