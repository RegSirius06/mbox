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


def test_carrier_observation_does_not_restart_core_for_failback():
    src = (JAVA / "MBoxVpnService.java").read_text()
    assert 'carriers.refresh(network, !isScreenAsleep())' in src
    assert 'process.waitFor(3, TimeUnit.SECONDS)' in src
    assert 'Mbd3Recovery.expired' in src
    assert 'QuicFailback' not in src


def test_monitor_handover_with_read_before_callback(tmp_path):
    """Compile the production monitor with a controllable Android API test double."""
    import subprocess
    sources = {
        "android/net/Network.java": """package android.net; public class Network {
    public java.net.URLConnection openConnection(java.net.URL url, java.net.Proxy proxy) throws java.io.IOException {
        throw new java.io.IOException("No real network in JVM harness");
    }
}""",
        "android/content/Context.java": """package android.content;
public class Context {
    public android.net.ConnectivityManager cm;
    public <T> T getSystemService(Class<T> t) { return t.isInstance(cm) ? t.cast(cm) : null; }
    public static final int MODE_PRIVATE=0;
    public String getPackageName() { return "io.mbox.android"; }
    public Context getApplicationContext() { return this; }
    public SharedPreferences getSharedPreferences(String n,int mode) { return null; }
    public android.content.pm.PackageManager getPackageManager() { return null; }
}""",
        "android/content/SharedPreferences.java": """package android.content;
public interface SharedPreferences {
    boolean getBoolean(String k,boolean d); String getString(String k,String d); long getLong(String k,long d);
    Editor edit(); interface Editor {
        Editor putBoolean(String k,boolean v); Editor putString(String k,String v); Editor putLong(String k,long v); void apply();
        Editor remove(String k); boolean commit();
    }
}""",
        "android/content/pm/PackageManager.java": """package android.content.pm; public class PackageManager {
    public static class Info { public String versionName; }
    public Info getPackageInfo(String p,int flags) { return null; }
}""",
        # UI-only dependencies of ReleaseUpdates. This harness exercises network
        # policy, not UI; fail loudly if any of these methods are unexpectedly used.
        "android/app/Activity.java": """package android.app;
public class Activity extends android.content.Context {
    public void runOnUiThread(Runnable r) { throw new AssertionError("unexpected UI"); }
    public boolean isFinishing() { throw new AssertionError("unexpected UI"); }
    public boolean isDestroyed() { throw new AssertionError("unexpected UI"); }
    public void finishAndRemoveTask() { throw new AssertionError("unexpected UI"); }
}""",
        "android/content/DialogInterface.java": """package android.content;
public interface DialogInterface {
    interface OnClickListener { void onClick(DialogInterface dialog, int which); }
}""",
        "android/app/AlertDialog.java": """package android.app;
public class AlertDialog {
    public static class Builder {
        public Builder(Activity a, int theme) { throw new AssertionError("unexpected UI"); }
        public Builder setTitle(CharSequence text) { throw new AssertionError("unexpected UI"); }
        public Builder setItems(CharSequence[] items, android.content.DialogInterface.OnClickListener listener) { throw new AssertionError("unexpected UI"); }
        public Builder setNegativeButton(CharSequence text, android.content.DialogInterface.OnClickListener listener) { throw new AssertionError("unexpected UI"); }
        public AlertDialog show() { throw new AssertionError("unexpected UI"); }
    }
}""",
        "android/widget/Toast.java": """package android.widget;
public class Toast {
    public static final int LENGTH_LONG = 1;
    public static Toast makeText(android.content.Context c, CharSequence text, int duration) { throw new AssertionError("unexpected UI"); }
    public void show() { throw new AssertionError("unexpected UI"); }
}""",
        "io/mbox/android/R.java": """package io.mbox.android;
public final class R { public static final class style { public static final int MBoxDialog = 1; } }""",
        "io/mbox/android/UiLanguage.java": """package io.mbox.android;
final class UiLanguage {
    static String text(android.content.Context c, String en, String ru) { throw new AssertionError("unexpected UI"); }
}""",
        "io/mbox/android/UpdateDownload.java": """package io.mbox.android;
final class UpdateDownload {
    static boolean busy() { throw new AssertionError("unexpected download"); }
    static boolean resetForTest() { throw new AssertionError("unexpected download"); }
}""",
        "io/mbox/android/MBoxEventLog.java": """package io.mbox.android;
final class MBoxEventLog {
    static void event(android.content.Context c, String event) { throw new AssertionError("unexpected event"); }
}""",
        "android/app/NotificationManager.java": """package android.app; public class NotificationManager { public void cancel(int n) {} }""",
        "org/json/JSONObject.java": """package org.json; public class JSONObject {
    public JSONObject(String s) {} public boolean optBoolean(String k,boolean d){return d;}
    public String optString(String k,String d){return d;} public String optString(String k){return "";}
    public long optLong(String k,long d){return d;} public JSONArray optJSONArray(String k){return null;}
}""",
        "org/json/JSONArray.java": """package org.json; public class JSONArray {
    public JSONArray(String s) {} public int length(){return 0;} public JSONObject optJSONObject(int i){return null;}
}""",
        "io/mbox/android/MBoxVpnService.java": """package io.mbox.android; public class MBoxVpnService {
    static boolean service, lockdown;
    static boolean hasUpdateService(){return service;}
    static boolean updateLockdownEnabled(){return lockdown;}
}""",
        "android/net/NetworkCapabilities.java": """package android.net;
public class NetworkCapabilities {
    public static final int NET_CAPABILITY_INTERNET=1, NET_CAPABILITY_NOT_VPN=2,
        NET_CAPABILITY_VALIDATED=3, NET_CAPABILITY_NOT_METERED=4,
        TRANSPORT_VPN=5, TRANSPORT_ETHERNET=6, TRANSPORT_WIFI=7, TRANSPORT_CELLULAR=8;
    public boolean vpn, internet=true, validated=true;
    public boolean hasCapability(int c) {
        if (c==NET_CAPABILITY_NOT_VPN) return !vpn;
        if (c==NET_CAPABILITY_INTERNET) return internet;
        if (c==NET_CAPABILITY_VALIDATED) return validated;
        return true;
    }
    public boolean hasTransport(int t) { return t==TRANSPORT_VPN && vpn; }
}""",
        "android/net/NetworkRequest.java": """package android.net;
public class NetworkRequest { public static class Builder {
    public Builder addCapability(int c) { return this; }
    public NetworkRequest build() { return new NetworkRequest(); }
}}""",
        "android/net/ConnectivityManager.java": """package android.net;
public class ConnectivityManager {
    public Network active;
    public java.util.Map<Network,NetworkCapabilities> networks;
    public NetworkCallback callback;
    public static class NetworkCallback {
        public void onAvailable(Network n) {}
        public void onLost(Network n) {}
        public void onCapabilitiesChanged(Network n, NetworkCapabilities c) {}
    }
    public Network getActiveNetwork() { return active; }
    public Network[] getAllNetworks() { return networks != null ? networks.keySet().toArray(new Network[0]) : active == null ? new Network[0] : new Network[]{active}; }
    public NetworkCapabilities getNetworkCapabilities(Network n) { return networks != null ? networks.get(n) : n == active ? new NetworkCapabilities() : null; }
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
    public static long elapsedRealtime() { return uptimeMillis(); }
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
        // The updater uses the same one-shot selector, without owning a callback.
        Network vpn=new Network(), wifi=new Network(), mobile=new Network(), local=new Network();
        NetworkCapabilities v=new NetworkCapabilities(); v.vpn=true;
        NetworkCapabilities w=new NetworkCapabilities(); w.validated=false;
        NetworkCapabilities cell=new NetworkCapabilities();
        NetworkCapabilities noInternet=new NetworkCapabilities(); noInternet.internet=false;
        cm.networks=new java.util.LinkedHashMap<>(); cm.active=vpn;
        cm.networks.put(vpn,v); cm.networks.put(wifi,w); cm.networks.put(mobile,cell); cm.networks.put(local,noInternet);
        check(UnderlyingNetworkMonitor.selectPreferredNetwork(cm,null)==mobile);
        check(!UnderlyingNetworkMonitor.isUsablePhysicalNetwork(cm,vpn));
        check(!UnderlyingNetworkMonitor.isUsablePhysicalNetwork(cm,local));
        cm.networks.remove(mobile);
        check(UnderlyingNetworkMonitor.selectPreferredNetwork(cm,null)==wifi);
        check(!UnderlyingNetworkMonitor.isUsablePhysicalNetwork(cm,mobile));
        cm.networks.remove(wifi);
        check(UnderlyingNetworkMonitor.selectPreferredNetwork(cm,null)==null);
        cm.networks.put(mobile,cell); cm.active=mobile;
        check(UnderlyingNetworkMonitor.selectPreferredNetwork(cm,null)==mobile);
        check(UnderlyingNetworkMonitor.selectPreferredNetwork(null,null)==null);
        check(cm.callback==null);
        // Exercise the actual updater's network policy with controlled Android API doubles.
        android.content.Context ctx=new android.content.Context(); ctx.cm=cm;
        check(ReleaseUpdates.updateNetwork(ctx)==mobile);
        check(ReleaseUpdates.networkUsable(ctx,mobile));
        cm.active=vpn;
        check(ReleaseUpdates.updateNetwork(ctx)==null); // no own service: respect another VPN
        check(!ReleaseUpdates.networkUsable(ctx,mobile));
        MBoxVpnService.service=true;
        check(ReleaseUpdates.updateNetwork(ctx)==mobile); // MBox owns the VPN
        check(!ReleaseUpdates.networkUsable(ctx,vpn));
        MBoxVpnService.lockdown=true;
        check(ReleaseUpdates.updateNetwork(ctx)==null);
        check(!ReleaseUpdates.networkUsable(ctx,mobile));
        MBoxVpnService.lockdown=false;
        check(ReleaseUpdates.networkUsable(ctx,mobile));
        cm.networks.remove(mobile);
        check(!ReleaseUpdates.networkUsable(ctx,mobile));
        check(ReleaseUpdates.updateNetwork(ctx)==null);
        check(!new ReleaseUpdates.Offer("v1.0.0-rc.1",12,"").downloadable());
        check(!new ReleaseUpdates.Offer("v1.0.0-rc.1",12,"sha256:invalid").downloadable());
        check(new ReleaseUpdates.Offer("v1.0.0-rc.1",12,"sha256:"+"a".repeat(64)).downloadable());
        check(!new ReleaseUpdates.Offer("v1.0.0-rc.1",ReleaseUpdates.MAX_APK+1,"sha256:"+"a".repeat(64)).downloadable());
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
                    str(JAVA / "UnderlyingNetworkMonitor.java"),
                    str(JAVA / "ReleaseUpdates.java"), str(JAVA / "ReleaseVersion.java"), *paths], check=True, timeout=30)
    result = subprocess.run(["java", "-cp", str(classes), "io.mbox.android.MonitorHarness"],
                            capture_output=True, text=True, check=True, timeout=10)
    assert "Monitor OK" in result.stdout
