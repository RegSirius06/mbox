"""Run the actual Java advice policy with a fake clock and Android API stubs.

This tests decisions, not Android notification delivery or VPN connectivity.
"""
from pathlib import Path
import shutil
import subprocess
import pytest

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'


def test_advice_policy_runtime(tmp_path):
    if not shutil.which('javac') or not shutil.which('java'):
        pytest.skip('JDK required for advice policy test')
    sources = {
        'android/content/Context.java': '''package android.content;
public class Context {
    public boolean active, enabled = true, canPost = true;
    public int attempts, posts;
    public boolean suggestedActive;
}''',
        'android/os/SystemClock.java': '''package android.os;
public class SystemClock {
    public static long now;
    public static long elapsedRealtime() { return now; }
}''',
        'android/net/Network.java': '''package android.net;
public class Network {
    public final int transport;
    public Network(int transport) { this.transport = transport; }
}''',
        'android/net/NetworkCapabilities.java': '''package android.net;
public class NetworkCapabilities {
    public static final int TRANSPORT_VPN=4, TRANSPORT_WIFI=1, TRANSPORT_CELLULAR=0;
    public static final int NET_CAPABILITY_NOT_VPN=15, NET_CAPABILITY_INTERNET=12;
    private final Network network;
    public NetworkCapabilities(Network network) { this.network = network; }
    public boolean hasTransport(int t) { return network.transport == t; }
    public boolean hasCapability(int c) { return network.transport != TRANSPORT_VPN; }
}''',
        'android/net/ConnectivityManager.java': '''package android.net;
public class ConnectivityManager {
    public NetworkCapabilities getNetworkCapabilities(Network n) {
        return new NetworkCapabilities(n);
    }
}''',
        'io/mbox/android/UnderlyingNetworkMonitor.java': '''package io.mbox.android;
import android.net.Network;
final class UnderlyingNetworkMonitor {
    Network network;
    Network currentNetwork() { return network; }
}''',
        'io/mbox/android/MBoxEventLog.java': '''package io.mbox.android;
import android.content.Context;
final class MBoxEventLog { static void event(Context c, String label) {} }''',
        'io/mbox/android/StabilitySettings.java': '''package io.mbox.android;
import android.content.Context;
final class StabilitySettings {
    static boolean active(Context c) { return c.active; }
    static boolean recommendations(Context c) { return c.enabled; }
    static void cancelOffer(Context c) {}
    static boolean notifyOffer(Context c, boolean test, boolean toActive) {
        c.attempts++;
        if (!c.canPost || !c.enabled || c.active == toActive) return false;
        c.posts++;
        c.suggestedActive = toActive;
        return true;
    }
}''',
        'io/mbox/android/AdviceHarness.java': '''package io.mbox.android;
import android.content.Context;
import android.net.*;
import android.os.SystemClock;
public class AdviceHarness {
    static final Network WIFI = new Network(NetworkCapabilities.TRANSPORT_WIFI);
    static final Network CELL = new Network(NetworkCapabilities.TRANSPORT_CELLULAR);
    final Context c = new Context();
    final ConnectivityManager cm = new ConnectivityManager();
    final UnderlyingNetworkMonitor monitor = new UnderlyingNetworkMonitor();
    final MaintenanceAdvice advice = new MaintenanceAdvice();
    static void check(boolean value, String name) {
        if (!value) throw new AssertionError(name);
    }
    void observe(long time, Network network, boolean connected) {
        SystemClock.now = time;
        monitor.network = network;
        advice.observe(c, cm, network, connected);
    }
    void failure(long time, boolean manual) {
        SystemClock.now = time;
        advice.failure(c, cm, monitor, manual);
    }
    public static void main(String[] args) {
        AdviceHarness h = new AdviceHarness();
        h.c.active = true;
        h.observe(0, WIFI, false);
        check(h.c.posts == 0, "wait for verified connection");
        h.observe(1, WIFI, true);
        check(h.c.posts == 1 && !h.c.suggestedActive, "immediate passive advice");
        h.observe(2, WIFI, false);
        h.observe(3, WIFI, true);
        check(h.c.posts == 1, "no duplicate after same-network carrier recovery");
        h.observe(4, null, false);
        h.observe(5, WIFI, true);
        check(h.c.posts == 2, "physical loss permits another recommendation");
        h.observe(6, CELL, true);
        h.observe(7, WIFI, true);
        check(h.c.posts == 3, "handover permits another recommendation");
        h.advice.reset(h.c);
        h.observe(8, WIFI, true);
        check(h.c.posts == 4, "new VPN start permits another recommendation");
        h = new AdviceHarness();
        h.observe(0, CELL, true);
        h.observe(600_000, CELL, true);
        check(h.c.posts == 0, "healthy passive mobile is untouched");
        h.failure(600_001, true);
        check(h.c.posts == 0, "one manual reconnect insufficient");
        h.failure(900_001, true);
        check(h.c.posts == 1 && h.c.suggestedActive, "two manual requests within five minutes");
        h = new AdviceHarness();
        h.observe(0, CELL, true);
        h.failure(1, true);
        h.failure(300_002, true);
        check(h.c.posts == 0, "expired manual window");
        h.failure(300_003, true);
        check(h.c.posts == 1, "new manual window");
        h = new AdviceHarness();
        h.observe(0, CELL, true);
        for (int i=1;i<=3;i++) {
            h.failure(i*100_000L, false);
            h.observe(i*100_000L+1, CELL, true);
        }
        check(h.c.posts == 1 && h.c.suggestedActive, "three auto failures in ten minutes");
        h = new AdviceHarness();
        h.observe(0, CELL, true);
        h.failure(1, false);
        h.observe(60_000, CELL, false);
        check(h.c.posts == 0, "59.999 seconds is not a long outage");
        h.observe(60_001, CELL, false);
        check(h.c.posts == 1, "one sixty-second outage is sufficient");
        h = new AdviceHarness();
        h.observe(0, CELL, false);
        SystemClock.now = 60_000;
        h.advice.sampleRecovery(h.c, h.cm, h.monitor);
        check(h.c.posts == 1, "startup/retry checkpoint catches long outage");
        h = new AdviceHarness();
        h.observe(0, CELL, true);
        h.failure(1, false);
        h.observe(1_000, null, false);
        h.observe(120_000, CELL, true);
        check(h.c.posts == 0, "physical absence is not VPN instability");
        h = new AdviceHarness();
        h.c.active = true;
        h.c.canPost = false;
        h.observe(0, WIFI, true);
        h.observe(59_999, WIFI, true);
        check(h.c.posts == 0 && h.c.attempts == 1, "failed publication is rate limited");
        h.c.canPost = true;
        h.observe(60_000, WIFI, true);
        check(h.c.posts == 1 && h.c.attempts == 2, "retry failed publication");
        h.c.enabled = false;
        h.observe(60_001, WIFI, true);
        check(h.c.posts == 1, "disabled recommendations");
        h.c.enabled = true;
        h.observe(60_002, WIFI, true);
        check(h.c.posts == 2, "reenabled recommendations");
        h.c.active = false;
        h.observe(60_003, WIFI, true);
        check(h.c.posts == 2, "no advice for correct mode");
    }
}''',
    }
    sources['io/mbox/android/MaintenanceAdvice.java'] = (JAVA / 'MaintenanceAdvice.java').read_text()
    paths = []
    for name, source in sources.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)
        paths.append(str(path))
    subprocess.run(['javac', '-d', str(tmp_path), *paths], check=True, timeout=30)
    subprocess.run(['java', '-cp', str(tmp_path), 'io.mbox.android.AdviceHarness'], check=True, timeout=30)
