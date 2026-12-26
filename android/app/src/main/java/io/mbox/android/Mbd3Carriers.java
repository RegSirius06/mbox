package io.mbox.android;

import android.content.Context;
import android.net.Network;
import android.os.SystemClock;
import android.util.Log;
import org.json.JSONObject;
import java.io.Closeable;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;

/** Owns only the protected gateways; the Go core owns Noise/APTCP. */
final class Mbd3Carriers implements Closeable {
    final Mbd3Recovery recovery = new Mbd3Recovery();
    private final Context context;
    private final String url;
    private final boolean debug, failback;
    private final TransportPolicy.Mode mode;
    private final File dir, descriptor;
    private Network network;
    private CronetBridge https;
    private QuicLabTransport quic;
    private long generation, nextRetry, httpsGeneration, quicGeneration;
    private boolean closed, lastAwake, lastActive;
    synchronized boolean activeMaintenance(){return lastActive;}
    Mbd3Carriers(Context c, String url, boolean debug, TransportPolicy.Mode mode, boolean failback) throws Exception {
        this.context=c; this.url=url; this.debug=debug; this.mode=mode; this.failback=failback;
        dir=Files.createTempDirectory(c.getCacheDir().toPath(),"mbox-mbd3-").toFile();
        descriptor=new File(dir,"carriers.json");
    }
    String path(){return descriptor.getAbsolutePath();}
    synchronized boolean refresh(Network next, boolean awake) throws Exception {
        if(closed || next==null) return false;
        boolean changed=!next.equals(network);
        if(changed){closeGateways(); network=next; nextRetry=0;}
        if(quic!=null && !quic.isAlive()){quic.close();quic=null;changed=true;}
        long now=SystemClock.elapsedRealtime();
        boolean active=StabilitySettings.active(context);
        boolean policyChanged=active!=lastActive;
        if(now>=nextRetry && (awake || active || generation==0 || changed)){
            nextRetry=now+30_000L;
            if(mode!=TransportPolicy.Mode.QUIC && https==null){
                try{https=CronetBridge.start(context,url,next,debug);httpsGeneration=generation+1;changed=true;}
                catch(Exception e){Log.w("MBox","MBD3 Cronet gateway unavailable");}
            }
            if(mode!=TransportPolicy.Mode.HTTPS && QuicLabTransport.configured(context) && quic==null){
                try{quic=new QuicLabTransport(context,next, SystemClock.elapsedRealtime()+5_000L);quicGeneration=generation+1;changed=true;}
                catch(Exception e){Log.w("MBox","MBD3 QUIC gateway unavailable");}
            }
        }
        if(changed || generation==0 || awake!=lastAwake || policyChanged){
            if (generation==0 || policyChanged)
                MBoxEventLog.event(context, active ? "MAINTENANCE_ACTIVE" : "MAINTENANCE_PASSIVE");
            if (generation==0 || awake!=lastAwake)
                MBoxEventLog.event(context, awake ? "SCREEN_AWAKE" : "SCREEN_ASLEEP");
            lastAwake=awake;
            lastActive=active;
            JSONObject json=new JSONObject();
            json.put("active",active);
            json.put("generation",++generation);
            json.put("https_generation",https==null?0:httpsGeneration);
            json.put("quic_generation",quic==null?0:quicGeneration);
            json.put("https",https==null?"":https.address());
            json.put("token",https==null?"":https.token());
            json.put("quic",quic==null?"":quic.unixPath());
            json.put("failback",mode==TransportPolicy.Mode.AUTO && failback && (awake || active));
            File tmp=new File(dir,"carriers.tmp");
            Files.write(tmp.toPath(),json.toString().getBytes(StandardCharsets.UTF_8));
            Files.move(tmp.toPath(),descriptor.toPath(),StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
            return changed;
        }
        return false;

    }
    synchronized boolean verified(String path, long id, Network current){
        if(closed || current==null || !current.equals(network)) return false;
        return "QUIC".equals(path) ? quic!=null && quic.isAlive() && id==quicGeneration : "HTTPS".equals(path) && https!=null && id==httpsGeneration;
    }
    private void closeGateways(){
        if(https!=null){try{https.close();}catch(Exception ignored){}https=null;}
        if(quic!=null){try{quic.close();}catch(Exception ignored){}quic=null;}
    }
    @Override public synchronized void close(){
        closed=true;closeGateways();new File(dir,"carriers.tmp").delete();descriptor.delete();dir.delete();
    }
}
