from pathlib import Path
import re
import runpy
import sqlite3
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'


def execute(tmp, main, classes, extra):
    files = [str(JAVA/(name+'.java')) for name in classes.split()]
    subprocess.run(['javac','-d',str(tmp),*files,*map(str,extra)],check=True)
    subprocess.run(['java','-cp',str(tmp),'io.mbox.android.'+main],cwd=tmp,check=True,timeout=20)


def test_packet_accounting_filters_and_event_projection(tmp_path):
    execute(tmp_path,'RC3Harness','TrafficReport PacketMeter JournalRecord Mbd3EventDiagnostics CoreDiagnostics',
            [ROOT/'tests/RC3Harness.java'])


def test_six_carrier_combinations_and_network_generations(tmp_path):
    # Small test doubles for gateways and Android. Selection, descriptor output
    # and verification all run inside production Mbd3Carriers.
    stubs = {
        'Context': 'package android.content; public class Context {public java.io.File getCacheDir(){return new java.io.File(".");}}',
        'Network': 'package android.net; public class Network {}',
        'SystemClock': 'package android.os; public class SystemClock {public static long elapsedRealtime(){return 1;}}',
        'Log': 'package android.util; public class Log {public static void w(String a,String b){}}',
        'JSONObject': 'package org.json; public class JSONObject extends java.util.HashMap<String,Object> {}',
        'CarrierHarness': '''package io.mbox.android;
import android.content.Context;
import android.net.Network;
import java.nio.file.*;
class MBoxEventLog { static void event(Context c,String e){} }
class StabilitySettings { static boolean on; static boolean active(Context c){return on;} }
class QuicLabTransport {
    static boolean configured=true;
    static boolean configured(Context c){return configured;}
    QuicLabTransport(Context c,Network n,long deadline){}
    boolean isAlive(){return true;}
    String unixPath(){return "q";}
    void close(){}
}
class CronetBridge {
    static CronetBridge start(Context c,String u,Network n,boolean d){return new CronetBridge();}
    String address(){return "h";}
    String token(){return "";}
    void close(){}
}
public class CarrierHarness {
    static void check(boolean ok){if(!ok) throw new AssertionError();}
    public static void main(String[] args) throws Exception {
        for(boolean active:new boolean[]{false,true}) for(TransportPolicy.Mode mode:TransportPolicy.Mode.values()) {
            StabilitySettings.on=active;
            Network n=new Network(), next=new Network();
            try(Mbd3Carriers c=new Mbd3Carriers(new Context(),"",false,mode,true)){
                check(c.refresh(n,true));
                boolean q=mode!=TransportPolicy.Mode.HTTPS, h=mode!=TransportPolicy.Mode.QUIC;
                check(c.verified("QUIC",1,n)==q && c.verified("HTTPS",1,n)==h && c.activeMaintenance()==active);
                check(Files.readString(Path.of(c.path())).contains("failback="+(q&&h)));
                check(c.refresh(next,true));
                check(!c.verified("QUIC",1,next) && !c.verified("HTTPS",1,n));
                check(c.verified("QUIC",2,next)==q && c.verified("HTTPS",2,next)==h);
            }
        }
        QuicLabTransport.configured=false;
        try(Mbd3Carriers c=new Mbd3Carriers(new Context(),"",false,TransportPolicy.Mode.QUIC,true)){
            Network n=new Network(); c.refresh(n,true);
            check(!c.verified("QUIC",1,n) && !c.verified("HTTPS",1,n));
        }
    }
}'''}
    for name,src in stubs.items():
        (tmp_path/(name+'.java')).write_text(src)
    execute(tmp_path,'CarrierHarness','TransportPolicy Mbd3Carriers Mbd3Recovery',tmp_path.glob('*.java'))


def test_usage_storage_sql_compaction_preserves_scopes():
    source=(JAVA/'TrafficStore.java').read_text()
    def sql(start):
        expr=source.split(start,1)[1].split(');',1)[0].split(';',1)[0]
        return ''.join(re.findall(r'"([^"]*)"',expr.replace('"+COLUMNS+"','scope,hour,app,path,net,rx,tx,first,last')
                   .replace('"+into+"','{into}').replace('"+filter+"','{filter}')))
    db=sqlite3.connect(':memory:')
    db.execute(sql('onCreate(SQLiteDatabase db) {').replace('db.execSQL(',''))
    for hour in [-1,24,48,49,73]:
        for scope in (0,1):
            key=(scope,hour,'pkg','QUIC','WIFI')
            for _ in range(2):
                db.execute(sql('String SEED = '),(*key,10,11))
                db.execute(sql('String ADD = '),(7,8,10,11,*key))
    for _ in range(2):
        for into,flt,remove in [('-1','hour<48','hour>=0'),('(hour/24)*24','hour<72 AND hour>=0','hour>0 AND hour%24<>0')]:
            statement = sql('filter += " AND hour>=0";')
            db.execute(statement.format(into=into,filter=flt))
            db.execute('DELETE FROM usage WHERE '+remove+' AND '+flt)
    for scope in (0,1):
        assert db.execute('SELECT hour,rx,tx FROM usage WHERE scope=? ORDER BY hour',(scope,)).fetchall()==[
            (-1,28,32),(48,28,32),(73,14,16)]


def test_reference_trace_rejects_bad_order_or_unobserved_rule():
    trace=runpy.run_path(str(ROOT/'security/rc3/check_trace.py'))
    rules=trace['plan']()
    for changed in (rules[::-1],rules[:-1],rules+rules[-1:]):
        with pytest.raises(ValueError):
            trace['check'](changed)


def test_lockdown_pause_and_snapshot_contract():
    service=(JAVA/'MBoxVpnService.java').read_text()
    runtime=(JAVA/'AppRuntime.java').read_text()
    for expr in ('.addRoute("0.0.0.0", 0)', '.addRoute("::", 0)', '.addDnsServer(AppRuntime.MAP_DNS)'):
        assert expr in runtime
    assert '.allowBypass(' not in runtime+service and '.addDisallowedApplication(' not in runtime+service
    assert service.index('ensureFailClosedVpnInterface();')<service.index('Process process = startCoreTransport();')
    stop=service.split('private void requestStop()',1)[1].split('private synchronized void ensureFailClosedVpnInterface()',1)[0]
    assert 'holdTun = isLockdownEnabled();' in service
    assert stop.index('thread.join()') < stop.index('cleanupCoreTransport();') < stop.index('VPN_LOCKDOWN_PAUSED')
    assert stop.index('VPN_LOCKDOWN_PAUSED') < stop.index('cleanupAllTransport();')
    for lifecycle in ('onDestroy()', 'onRevoke()'):
        block=service.split('public void '+lifecycle,1)[1]
        assert block.index('holdTun = false;')<block.index('requestStop()')
    bridge=(JAVA/'TrafficBridge.java').read_text()
    assert bridge.index('if (MBoxVpnService.paused())') < bridge.index('Os.write(') < bridge.index('meter.accept(')
    assert 'OsConstants.POLLOUT' in bridge and 'OsConstants.EAGAIN' in bridge
    assert 'Os.fcntlInt' not in bridge
    assert 'info.sharedUserId == null' in bridge and 'names.length != 1' in bridge
    snapshot=(JAVA/'JournalSnapshot.java').read_text()
    for word in ('APPLICATION','VPN','NETWORK','CORE','EVENT JOURNAL','Policy=', 'Last error=',
                 'Verified transport=', 'connected_s=', 'IPv4 default=', 'IPv6 default=', 'Doze=', 'QUIC DATAGRAM='):
        assert word in snapshot
    for secret in ('ProfileStore.', 'getLastError()', 'SubscriptionStore.', 'TrafficStore.', 'logcat', 'getHostAddress('):
        assert secret not in snapshot
    ui=(JAVA/'MainActivity.java').read_text()
    for path in ('AUTO','QUIC','HTTPS'):
        for mode in ('Active','Passive'):
            assert ui.count(path+' + '+mode)>=2
    assert 'refresh_offline", false' in ui and 'ReleaseUpdates.maybeCheck(this)' in ui


def test_real_journal_queue_overflow_rotation_and_clear(tmp_path):
    stubs={
        'Context':'''package android.content;
public class Context {
    public java.io.File getFilesDir(){return new java.io.File(".");}
    public Context getApplicationContext(){return this;}
    public Context getContentResolver(){return this;}
    public java.io.OutputStream openOutputStream(android.net.Uri uri,String mode) throws Exception {
        if(!"wt".equals(mode))throw new AssertionError();
        return new java.io.FileOutputStream("export.txt");
    }
}''',
        'Uri':'package android.net; public class Uri {}',
        'Handler':'package android.os; public class Handler {public void post(Runnable r){r.run();}}',
        'SystemClock':'package android.os; public class SystemClock {public static long elapsedRealtime(){return 100;}}',
        'JournalHarness':'''package io.mbox.android;
import android.content.Context;
import android.os.Handler;
import java.nio.file.*;
import java.util.concurrent.*;
class JournalSnapshot {
    static String capture(Context c,long lost){return "drops="+lost+"\\n";}
}
public class JournalHarness {
    static void check(boolean ok){if(!ok) throw new AssertionError();}
    public static void main(String[] args) throws Exception {
        Context c=new Context();
        Path dir=Files.createDirectory(Path.of("event-journal"));
        Files.write(dir.resolve("current.log"),new byte[512*1024]);
        java.lang.reflect.Field field=MBoxEventLog.class.getDeclaredField("WRITER");
        field.setAccessible(true);
        ThreadPoolExecutor writer=(ThreadPoolExecutor)field.get(null);
        CountDownLatch gate=new CountDownLatch(1);
        writer.submit(()->{gate.await(); return null;});
        for(int i=0;i<257;i++) MBoxEventLog.event(c,"SCREEN_ON");
        gate.countDown();
        CountDownLatch drained=new CountDownLatch(1);
        writer.getQueue().put(drained::countDown);
        check(drained.await(5,TimeUnit.SECONDS));
        MBoxEventLog.event(c,"USER_CONNECT");
        MBoxEventLog.event(c,"untrusted=https://invalid.example");
        CountDownLatch done=new CountDownLatch(1);
        MBoxEventLog.export(c,new android.net.Uri(),new Handler(),done::countDown,()->{throw new AssertionError();});
        check(done.await(6,TimeUnit.SECONDS));
        String text=Files.readString(Path.of("export.txt"));
        check(text.startsWith("drops=1") && text.contains("seq=258 source=USER event=USER_CONNECT dropped=1"));
        check(!text.contains("untrusted") && Files.size(dir.resolve("previous.log"))==512*1024);
        CountDownLatch cleared=new CountDownLatch(1);
        MBoxEventLog.clear(c,new Handler(),cleared::countDown);
        check(cleared.await(5,TimeUnit.SECONDS));
        check(!Files.exists(dir.resolve("previous.log")) && !Files.exists(dir.resolve("current.log")));
    }
}'''}
    for name,src in stubs.items():
        (tmp_path/(name+'.java')).write_text(src)
    execute(tmp_path,'JournalHarness','MBoxEventLog JournalRecord',tmp_path.glob('*.java'))
