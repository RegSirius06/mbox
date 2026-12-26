package io.mbox.android;

import java.nio.ByteBuffer;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Random;

public class RC3Harness {
    static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    static byte[] tcp(int seq, int n, boolean down) {
        byte[] p = new byte[40+n];
        ByteBuffer b=ByteBuffer.wrap(p);
        b.put(0,(byte)0x45).putShort(2,(short)p.length).put(9,(byte)6);
        b.putInt(12,down?2:1).putInt(16,down?1:2);
        b.putShort(20,(short)(down?443:1234)).putShort(22,(short)(down?1234:443));
        b.putInt(24,seq).put(32,(byte)0x50);
        return p;
    }
    static void packets() {
        int[] counts = new int[4];
        PacketMeter m=new PacketMeter((proto,l,r)->{
            counts[3]++;
            if(proto==17) throw new SecurityException();
            check(l.getPort()==1234 && r.getPort()==443 && l.getAddress().getAddress()[3]==1);
            return "app";
        });
        PacketMeter.Sink sink=(app,down,n)->counts[app.isEmpty()?2:down?1:0]+=n;
        for(int seq:new int[]{0,0,20,5,10,15}) m.accept(tcp(seq,10,false),50,false,1,sink);
        m.accept(tcp(-5,10,true),50,true,2,sink);
        m.accept(tcp(0,10,true),50,true,3,sink);
        check(Arrays.equals(counts,new int[]{30,15,0,1}));
        byte[] p = new byte[60];
        ByteBuffer b=ByteBuffer.wrap(p);
        b.put(0,(byte)0x60).putShort(4,(short)20).put(6,(byte)60).put(40,(byte)17)
                .putShort(48,(short)3456).putShort(50,(short)443).putShort(52,(short)12);
        m.accept(p,60,false,4,sink);
        m.accept(p,60,false,5,sink);
        check(counts[2]==8 && counts[3]==2);
        b.put(6,(byte)44);
        m.accept(p,60,false,6,sink);
        p=tcp(4,5,false);
        ByteBuffer.wrap(p).putInt(16,0xc6120002).putShort(22,(short)53);
        m.accept(p,p.length,false,7,sink);
        p=tcp(8,5,false); p[6]=0x20;
        m.accept(p,p.length,false,8,sink);
        m.accept(p,2,false,9,sink);
        new PacketMeter((proto,l,r)->PacketMeter.INTERNAL).accept(tcp(0,10,false),50,false,9,sink);
        check(Arrays.equals(counts,new int[]{30,15,8,2}));
        PacketMeter.Sequence s=new PacketMeter.Sequence();
        for(int i=0;i<100;i++) check(s.unique(30*i,5)==5);
        check(s.unique(0,3000)<=2500 && s.unique(0,3000)==0);
        Random r=new Random(13);
        for(int i=0;i<30000;i++) {
            byte[] frame=new byte[r.nextInt(160)];
            r.nextBytes(frame);
            m.accept(frame,frame.length,true,11,sink);
        }
    }
    static void totals() {
        TrafficReport r=new TrafficReport(2,1,1,100);
        for(int d:new int[]{93,94,100,101}) r.add(d*24,"app","QUIC","WIFI",20,10,1,2);
        r.add(96*24,"app","HTTPS","WIFI",200,10,1,2);
        r.add(96*24,"app","QUIC","MOBILE",200,10,1,2);
        check(r.total.rx==40 && r.total.tx==20 && r.chart.size()==7);
        check(r.chart.values().stream().mapToLong(t->t.total()).sum()==60);
        r=new TrafficReport(4,0,0,100);
        r.add(-1,"old","HTTPS","MOBILE",9,1,1,2);
        r.add(2400,"new","QUIC","OTHER",6,4,3,4);
        r.add(2401,"new","HTTPS","WIFI",0,5,5,6);
        check(r.ordered().get(0).pkg.equals("new") && r.total.total()==25);
        check(r.total.bytes("HTTPS")==15 && r.total.bytes("OTHER")==10 && r.from==1 && r.to==6);
        check(new TrafficReport(1,0,0,100).chart.size()==24 && new TrafficReport(3,0,0,100).chart.size()==30);
    }
    static void journal() {
        check(JournalRecord.format("USER_CONNECT",Instant.EPOCH,4,5,2)
                .equals("1970-01-01T00:00:00Z mono_ms=4 seq=5 source=USER event=USER_CONNECT dropped=2\n"));
        for(String bad:new String[]{"URL=https://example.invalid","EVENT\nFAKE","PSK=invalid","ID".repeat(55)})
            check(JournalRecord.format(bad,Instant.EPOCH,0,0,0)==null);
        ArrayList<String> events=new ArrayList<>();
        Mbd3EventDiagnostics d=new Mbd3EventDiagnostics(events::add);
        for(String marker:new String[]{"OPEN_OK_QUIC","RESUME_FAILED_QUIC","RESUME_OK_HTTPS",
                "PREFLIGHT_FAILED_HTTPS","OPEN_OK_HTTPS extra","OPEN_OK_HTTPS\nmessage","OPEN_OK_FAKE"})
            d.accept("NET stage=MBD3 code="+marker, 1);
        check(events.size()==4);
        d.verified("QUIC",2);
        d.verified("HTTPS",0);
        d.verified("HTTPS",3);
        check(events.size()==7 && events.get(6).equals("MBD3_SWITCH_QUIC_TO_HTTPS"));
        CoreDiagnostics c=new CoreDiagnostics();
        check(c.acceptBuild("NET stage=PROCESS code=CORE_BUILD 1.0.0-rc.3-abcdef")!=null);
        check(c.acceptBuild("NET stage=PROCESS code=CORE_BUILD https://example.invalid")==null);
        check(c.acceptStats("NET stage=STATS code=CORE_STATS tcp_up=14 tcp_down=2 udp_up=3 udp_down=4 udp_up_bytes=6 udp_down_bytes=3 tcp_flows=1 udp_flows=3",1000));
        check(c.describe(3000).contains("age: 2 s") && !c.describe(3000).contains("example.invalid"));
    }
    public static void main(String[] args) { packets(); totals(); journal(); }
}
