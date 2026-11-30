"""Regression guards for event-driven recovery and failback observation.
Physical Android handover and Doze still require a device test.
"""
from pathlib import Path

JAVA = Path(__file__).resolve().parents[1] / "android/app/src/main/java/io/mbox/android"


def test_fresh_network_reads_do_not_consume_callback_baseline():
    src = (JAVA / "UnderlyingNetworkMonitor.java").read_text()
    readers = src.split("synchronized Network currentNetwork()", 1)[1].split("private void scheduleReconcile()", 1)[0]
    assert "current =" not in readers
    assert "selectPreferredNetwork()" in readers
    reconcile = src.split("private void reconcile()", 1)[1].split("private Network selectPreferredNetwork()", 1)[0]
    assert reconcile.index("previous = current;") < reconcile.index("current = selected;")
    assert "listener.onUnderlyingNetworkChanged(previous, selected)" in reconcile


def test_retry_backoff_is_event_interruptible_and_bounded():
    src = (JAVA / "MBoxVpnService.java").read_text()
    wait = src.split("private void awaitRetryDelay(", 1)[1].split("private void deferLabRetryDuringSleep(", 1)[0]
    for guard in ("desiredRunning", "!stopping.get()", "!terminalFailure", "generation == underlyingChangeGeneration.get()", "signal == sleepRecoverySignals.get()", "if (left <= 0) break;", "sleepRecoveryGate.wait(left)"):
        assert guard in wait
    assert "Thread.sleep(actualDelay)" not in src
    assert "awaitRetryDelay(actualDelay, attemptNetworkGeneration, attemptSleepSignal)" in src
    start = src.split("if (ACTION_START.equals(action)) {", 1)[1].split("} else if (!desiredRunning)", 1)[0]
    assert "sleepRecoverySignals.incrementAndGet()" in start
    assert "sleepRecoveryGate.notifyAll()" in start


def test_short_probe_has_fine_observation_without_idle_polling():
    src = (JAVA / "MBoxVpnService.java").read_text()
    probe = (JAVA / "QuicFailback.java").read_text()
    assert "boolean probeInFlight() { return probe != null; }" in probe
    block = src.split("if (failback.probeInFlight()) {", 1)[1].split("if (!desiredRunning) break;", 1)[0]
    assert "process.waitFor(250, TimeUnit.MILLISECONDS)" in block
    assert "else if (process.waitFor(3, TimeUnit.SECONDS))" in block
    assert "FAILBACK_PROBE_STARTED" in probe
    assert "FAILBACK_PROBE_H3_OK" in probe
    assert "FAILBACK_PROBE_FAILED" in probe
    assert "FAILBACK_PROBE_CANCELLED_IDLE" in probe


def test_monitor_handover_with_read_before_callback(tmp_path):
    """Compile the production monitor with a controllable Android API test double."""
    import subprocess
    sources = {
        "android/net/Network.java": """package android.net; public class Network {}""",
        "android/net/NetworkCapabilities.java": """package android.net;
public class NetworkCapabilities {
    public static final int NET_CAPABILITY_INTERNET=1, NET_CAPABILITY_NOT_VPN=2,
        NET_CAPABILITY_VALIDATED=3, NET_CAPABILITY_NOT_METERED=4,
        TRANSPORT_VPN=5, TRANSPORT_ETHERNET=6, TRANSPORT_WIFI=7, TRANSPORT_CELLULAR=8;
    public boolean hasCapability(int c) { return true; }
    public boolean hasTransport(int t) { return false; }
}""",
        "android/net/NetworkRequest.java": """package android.net;
public class NetworkRequest { public static class Builder {
    public Builder addCapability(int c) { return this; }
    public NetworkRequest build() { return new NetworkRequest(); }
}}""",
        "android/net/ConnectivityManager.java": """package android.net;
public class ConnectivityManager {
    public Network active;
    public NetworkCallback callback;
    public static class NetworkCallback {
        public void onAvailable(Network n) {}
        public void onLost(Network n) {}
        public void onCapabilitiesChanged(Network n, NetworkCapabilities c) {}
    }
    public Network getActiveNetwork() { return active; }
    public Network[] getAllNetworks() { return active == null ? new Network[0] : new Network[]{active}; }
    public NetworkCapabilities getNetworkCapabilities(Network n) { return n == active ? new NetworkCapabilities() : null; }
    public void registerNetworkCallback(NetworkRequest r, NetworkCallback c) { callback=c; }
    public void unregisterNetworkCallback(NetworkCallback c) { callback=null; }
}""",
        "android/os/Looper.java": """package android.os; public class Looper {
    public static Looper getMainLooper() { return new Looper(); }
}""",
        "android/os/Handler.java": """package android.os; public class Handler {
    private static Runnable pending;
    public Handler(Looper l) {}
    public void removeCallbacks(Runnable r) { if (pending==r) pending=null; }
    public void postDelayed(Runnable r, long delay) { pending=r; }
    public static void drain() { Runnable r=pending; pending=null; if(r!=null) r.run(); }
}""",
        "android/os/SystemClock.java": """package android.os; public class SystemClock {
    public static long uptimeMillis() { return System.nanoTime()/1000000; }
}""",
        "io/mbox/android/MonitorHarness.java": """package io.mbox.android;
import android.net.*;
import android.os.Handler;
import java.util.ArrayList;
public class MonitorHarness {
    static void check(boolean ok) { if(!ok) throw new AssertionError("network handover lost"); }
    public static void main(String[] args) throws Exception {
        ConnectivityManager cm=new ConnectivityManager();
        Network a=new Network(), b=new Network(), c=new Network();
        cm.active=a;
        ArrayList<Network> old=new ArrayList<>(), next=new ArrayList<>();
        try (UnderlyingNetworkMonitor m=new UnderlyingNetworkMonitor(cm,(p,n)->{old.add(p);next.add(n);})) {
            cm.active=b; cm.callback.onAvailable(b);
            check(m.currentNetwork()==b); Handler.drain();
            check(old.size()==1 && old.get(0)==a && next.get(0)==b);
            cm.active=c; cm.callback.onAvailable(c);
            check(m.awaitUsableNetwork(100)==c); Handler.drain();
            check(old.size()==2 && old.get(1)==b && next.get(1)==c);
            cm.active=a; cm.callback.onAvailable(a);
            check(m.awaitUsableNetwork()==a); Handler.drain();
            check(old.size()==3 && old.get(2)==c && next.get(2)==a);
            cm.active=null; cm.callback.onLost(a);
            check(m.currentNetwork()==null); Handler.drain();
            check(old.size()==4 && old.get(3)==a && next.get(3)==null);
            cm.active=b; cm.callback.onAvailable(b); Handler.drain();
            check(m.currentNetwork()==b);
            cm.callback.onCapabilitiesChanged(b,new NetworkCapabilities()); Handler.drain();
            check(old.size()==4);
        }
        System.out.println("Monitor OK");
    }
}""",
    }
    paths = []
    for name, source in sources.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)
        paths.append(str(path))
    classes = tmp_path / "classes"
    classes.mkdir()
    subprocess.run(["javac", "--release", "17", "-d", str(classes),
                    str(JAVA / "UnderlyingNetworkMonitor.java"), *paths], check=True, timeout=30)
    result = subprocess.run(["java", "-cp", str(classes), "io.mbox.android.MonitorHarness"],
                            capture_output=True, text=True, check=True, timeout=10)
    assert "Monitor OK" in result.stdout
