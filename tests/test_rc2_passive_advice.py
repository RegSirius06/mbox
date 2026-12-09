"""Local-only recommendations; Android delivery still requires a device test."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'


def test_maintenance_advice_policy(tmp_path):
    sources = {
        'android/content/Context.java': 'package android.content; public class Context {}',
        'android/net/Network.java': 'package android.net; public class Network {}',
        'android/net/NetworkCapabilities.java': '''package android.net;
public class NetworkCapabilities {
    public static final int TRANSPORT_VPN=0, TRANSPORT_WIFI=1, TRANSPORT_CELLULAR=2;
    public static final int NET_CAPABILITY_NOT_VPN=3, NET_CAPABILITY_INTERNET=4;
    public int transport;
    public NetworkCapabilities(int t) { transport=t; }
    public boolean hasTransport(int t) { return transport==t; }
    public boolean hasCapability(int c) { return c!=NET_CAPABILITY_NOT_VPN || transport!=TRANSPORT_VPN; }
}''',
        'android/net/ConnectivityManager.java': '''package android.net;
public class ConnectivityManager {
    public java.util.Map<Network,NetworkCapabilities> networks=new java.util.HashMap<>();
    public NetworkCapabilities getNetworkCapabilities(Network n) { return networks.get(n); }
}''',
        'android/os/SystemClock.java': '''package android.os;
public class SystemClock {
    public static long now;
    public static long elapsedRealtime() { return now; }
}''',
        'io/mbox/android/StabilitySettings.java': '''package io.mbox.android;
import android.content.Context;
final class StabilitySettings {
    static boolean active=true, enabled=true;
    static int mobile, wifi, cancelled;
    static boolean active(Context c) { return active; }
    static boolean recommendations(Context c) { return enabled; }
    static void cancelOffer(Context c) { cancelled++; }
    static void notifyOffer(Context c, boolean test, boolean toActive) { if(toActive) mobile++; else wifi++; }
}''',
        'io/mbox/android/MBoxEventLog.java': '''package io.mbox.android;
import android.content.Context;
final class MBoxEventLog {
    static String last;
    static void event(Context c,String label) { last=label; }
}''',
        'io/mbox/android/MaintenanceAdviceHarness.java': '''package io.mbox.android;
import android.content.Context;
import android.net.*;
import android.os.SystemClock;
public class MaintenanceAdviceHarness {
    static void check(boolean ok) { if(!ok) throw new AssertionError("maintenance advice"); }
    public static void main(String[] args) {
        Context c=new Context(); ConnectivityManager cm=new ConnectivityManager();
        Network wifi=new Network(), cell=new Network(), anotherCell=new Network(), vpn=new Network();
        cm.networks.put(wifi,new NetworkCapabilities(NetworkCapabilities.TRANSPORT_WIFI));
        cm.networks.put(cell,new NetworkCapabilities(NetworkCapabilities.TRANSPORT_CELLULAR));
        cm.networks.put(anotherCell,new NetworkCapabilities(NetworkCapabilities.TRANSPORT_CELLULAR));
        cm.networks.put(vpn,new NetworkCapabilities(NetworkCapabilities.TRANSPORT_VPN));
        MaintenanceAdvice a=new MaintenanceAdvice();
        a.observe(c,cm,wifi,true); check("UNDERLYING_WIFI".equals(MBoxEventLog.last));
        SystemClock.now=179999; a.observe(c,cm,wifi,true); check(StabilitySettings.wifi==0);
        SystemClock.now++; a.observe(c,cm,wifi,false); check(StabilitySettings.wifi==0);
        a.observe(c,cm,wifi,true); a.observe(c,cm,wifi,true); check(StabilitySettings.wifi==1);
        a.observe(c,cm,cell,true); check("UNDERLYING_CELLULAR".equals(MBoxEventLog.last));
        check(StabilitySettings.mobile==0);
        StabilitySettings.active=false; a.observe(c,cm,cell,true);
        a.failure(c,cm,cell,false); a.failure(c,cm,cell,false); check(StabilitySettings.mobile==0);
        SystemClock.now+=300001; a.failure(c,cm,cell,false); check(StabilitySettings.mobile==0);
        a.failure(c,cm,anotherCell,false); check(StabilitySettings.mobile==0);
        a.failure(c,cm,cell,false); a.failure(c,cm,cell,false); a.failure(c,cm,cell,false);
        check(StabilitySettings.mobile==1);
        a.observe(c,cm,anotherCell,true);
        a.failure(c,cm,anotherCell,true); check(StabilitySettings.mobile==1);
        SystemClock.now+=600001; a.failure(c,cm,anotherCell,true); check(StabilitySettings.mobile==1);
        a.failure(c,cm,anotherCell,true); check(StabilitySettings.mobile==2);
        a.observe(c,cm,vpn,true); check("UNDERLYING_NONE".equals(MBoxEventLog.last));
        a.failure(c,cm,vpn,true); check(StabilitySettings.mobile==2);
        a.reset(c); StabilitySettings.enabled=false; StabilitySettings.active=true;
        a.observe(c,cm,wifi,true); SystemClock.now+=180001; a.observe(c,cm,wifi,true);
        check(StabilitySettings.wifi==1);
        StabilitySettings.active=false; a.observe(c,cm,cell,true);
        for(int i=0;i<5;i++) a.failure(c,cm,cell,false); check(StabilitySettings.mobile==2);
        check(!StabilitySettings.active); // advice never writes the user's mode
        System.out.println("MaintenanceAdvice OK");
    }
}''',
    }
    paths = []
    for name, source in sources.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)
        paths.append(str(path))
    subprocess.run(['javac', '--release', '17', '-d', str(tmp_path),
                    str(JAVA/'MaintenanceAdvice.java'), *paths], check=True, timeout=30)
    result = subprocess.run(['java', '-cp', str(tmp_path), 'io.mbox.android.MaintenanceAdviceHarness'],
                            check=True, capture_output=True, text=True, timeout=10)
    assert 'MaintenanceAdvice OK' in result.stdout


def test_advice_never_changes_mode_or_restarts_vpn():
    settings = (JAVA/'StabilitySettings.java').read_text()
    notify = settings.split('static void notifyOffer', 1)[1]
    assert 'getBoolean("active",true)' in settings
    assert '.putBoolean("active"' not in notify
    assert 'recommendations(c)' in notify and 'active(c) == toActive' in notify
    advice = (JAVA/'MaintenanceAdvice.java').read_text()
    assert 'TRANSPORT_VPN' in advice and 'NET_CAPABILITY_NOT_VPN' in advice
    assert 'startService(' not in advice and 'sendSignal(' not in advice
    assert 'StabilitySettings.set(' not in advice
    service = (JAVA/'MBoxVpnService.java').read_text()
    assert 'recordCarrierLoss(true)' in service and 'recordCarrierLoss(false)' in service
    assert 'maintenanceAdvice.observe(this, connectivityManager, network,' in service
