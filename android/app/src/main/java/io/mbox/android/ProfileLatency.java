package io.mbox.android;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.Network;
import android.os.SystemClock;
import org.json.JSONObject;
import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

/** Explicit, bounded protected preflight test; never changes the active subscription. */
final class ProfileLatency {
    private static final AtomicBoolean RUNNING=new AtomicBoolean();
    private ProfileLatency() {}
    static final class Job {
        final AtomicBoolean cancelled = new AtomicBoolean();
        final AtomicReference<Process> child = new AtomicReference<>();
        void cancel() {
            cancelled.set(true);
            Process p = child.get();
            if (p != null) p.destroyForcibly();
        }
    }
    static Job measure(MainActivity a, String id, java.util.function.BiConsumer<Integer,String> result,
                       java.util.function.Consumer<String> done) {
        if (!RUNNING.compareAndSet(false,true)) return null;
        Job job = new Job();
        Context c = a.getApplicationContext();
        new Thread(() -> {
            String summary = UiLanguage.text(c,"Check again · Origin RTT","Проверить снова · RTT до Origin");
            try {
                int index = 0;
                for (SubscriptionStore.ProbeEntry entry:SubscriptionStore.probeEntries(c,id)) {
                    if (job.cancelled.get() || a.isDestroyed() || a.isFinishing()) break;
                    if (MBoxVpnService.updateLockdownEnabled()) {
                        summary = UiLanguage.text(c,"Unavailable with Android Lockdown","Недоступно при Lockdown Android"); break;
                    }
                    ConnectivityManager cm=c.getSystemService(ConnectivityManager.class);
                    Network network=UnderlyingNetworkMonitor.selectPreferredNetwork(cm,null);
                    String answer;
                    if (network == null) answer=UiLanguage.text(c,"No physical network","Нет физической сети");
                    else try { answer=probe(c,entry.candidate,network,job.cancelled,job.child); }
                    catch(Exception ignored) { answer=UiLanguage.text(c,"Profile check failed","Ошибка проверки профиля"); }
                    final int row=index++;
                    final String value=answer;
                    a.runOnUiThread(() -> { if (!job.cancelled.get() && !a.isDestroyed() && !a.isFinishing()) result.accept(row,value); });
                }
            } catch(Exception ignored) {
                summary=UiLanguage.text(c,"Cannot read subscription","Не удалось прочитать подписку");
            } finally {
                RUNNING.set(false);
                final String message=summary;
                a.runOnUiThread(() -> { if (!job.cancelled.get() && !a.isDestroyed() && !a.isFinishing()) done.accept(message); });
            }
        },"MBox-profile-preflight").start();
        return job;
    }
    private static String probe(Context c, ProfileStore.Candidate x, Network network, AtomicBoolean cancel,
                                AtomicReference<Process> child) throws Exception {
        try (ProfileStore.RuntimeMaterialization config=ProfileStore.materializeProbeConfig(c,x)) {
            CronetBridge https=null;
            QuicLabTransport quic=null;
            File descriptor=new File(config.configFile.getParentFile(),"carriers.json");
            Process process=null;
            try {
                try { https=CronetBridge.start(c,x.endpoint,network,false); } catch(Exception ignored) { }
                if (!cancel.get() && !x.quicUrl.isEmpty()) try {
                    ProfileStore.QuicConfig q=new ProfileStore.QuicConfig(x.quicUrl,x.quicCaPem,x.quicServerName);
                    quic=new QuicLabTransport(c,network,SystemClock.elapsedRealtime()+5_000L,q,config.configFile);
                } catch(Exception ignored) { }
                if(cancel.get() || MBoxVpnService.updateLockdownEnabled()) return UiLanguage.text(c,"Cancelled","Отменено");
                if(https==null && quic==null) return UiLanguage.text(c,"Protected gateways unavailable","Защищённые шлюзы недоступны");
                JSONObject d=new JSONObject().put("generation",1)
                        .put("https_generation",https==null?0:1).put("quic_generation",quic==null?0:1)
                        .put("https",https==null?"":https.address()).put("token",https==null?"":https.token())
                        .put("quic",quic==null?"":quic.unixPath()).put("failback",false);
                Files.write(descriptor.toPath(),d.toString().getBytes(StandardCharsets.UTF_8));
                String binary=c.getApplicationInfo().nativeLibraryDir+"/libmbox.so";
                ProcessBuilder pb=new ProcessBuilder(binary,"-config",config.configFile.getAbsolutePath()).redirectErrorStream(true);
                pb.environment().put("MBOX_PROBE_ONLY","1");
                pb.environment().put("MBOX_DEVICE_ID",ProfileStore.installationDeviceId(c));
                pb.environment().put("MBOX_MBD3_CARRIERS",descriptor.getAbsolutePath());
                process=pb.start(); child.set(process);
                if(cancel.get() || MBoxVpnService.updateLockdownEnabled()) return UiLanguage.text(c,"Cancelled","Отменено");
                try(OutputStream stdin=process.getOutputStream()) { ProfileStore.writeProbeKeys(x,stdin); }
                if(!process.waitFor(12,TimeUnit.SECONDS)) return UiLanguage.text(c,"Check timed out","Время проверки истекло");
                String unavailable=UiLanguage.text(c,"unavailable","недоступен");
                String q=quic==null ? (x.quicUrl.isEmpty()?UiLanguage.text(c,"not configured","не настроен"):unavailable):unavailable;
                String h=unavailable;
                boolean reported=false;
                boolean configFailed=false;
                try(BufferedReader lines=new BufferedReader(new InputStreamReader(process.getInputStream(),StandardCharsets.UTF_8))) {
                    String line;
                    while((line=lines.readLine())!=null) {
                        if (line.contains("NET stage=PROCESS code=CORE_FATAL_CONFIG") ||
                                line.contains("NET stage=MBD3 code=PATH_PROBE_UNAVAILABLE")) configFailed=true;
                        int pos=line.indexOf("NET stage=MBD3 code=PATH_RTT path=");
                        if(pos<0) continue;
                        String[] fields=line.substring(pos+"NET stage=MBD3 code=PATH_RTT path=".length()).split(" ms=",2);
                        if(fields.length!=2 || !fields[1].matches("-1|[0-9]{1,5}")) continue;
                        reported=true;
                        if ("-1".equals(fields[1])) continue;
                        if("QUIC".equals(fields[0])) q=fields[1]+" ms";
                        if("HTTPS".equals(fields[0])) h=fields[1]+" ms";
                    }
                }
                if(configFailed) return UiLanguage.text(c,"Core configuration rejected","Ядро отклонило конфигурацию");
                if(!reported) return UiLanguage.text(c,"Core returned no measurements; check build","Ядро не вернуло измерения; проверьте сборку");
                return "QUIC: "+q+" · HTTPS: "+h;
            } finally {
                if(process!=null) { child.compareAndSet(process,null); if(process.isAlive()) process.destroyForcibly(); }
                if(quic!=null) quic.close();
                if(https!=null) https.close();
            }
        }
    }
}
