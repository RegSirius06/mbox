package io.mbox.android;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import java.util.TreeMap;

/** Hours are local civil hours at capture. -1 is the all-time prehistory bucket. */
final class TrafficReport {
    static final String[] PERIODS = {"session","today","7d","30d","all"};
    static final String[] NETWORKS = {"","WIFI","MOBILE","OTHER"};
    static final String[] PATHS = {"","QUIC","HTTPS"};
    static class Totals {
        long rx, tx;
        long total() { return rx + tx; }
        void add(long in, long out) { rx += in; tx += out; }
    }
    static final class Group extends Totals {
        final String pkg;
        final TreeMap<String,Totals> split = new TreeMap<>();
        Group(String name) { pkg=name; }
        void add(String path, String network, long in, long out) {
            add(in, out);
            split.computeIfAbsent(path+"/"+network, k -> new Totals()).add(in,out);
        }
        long bytes(String key) {
            long sum = 0;
            for (Map.Entry<String, Totals> e : split.entrySet())
                if (e.getKey().startsWith(key+"/") || e.getKey().endsWith("/"+key)) sum += e.getValue().total();
            return sum;
        }
    }

    final int period;
    final String path, network;
    final long today, first;
    final Group total = new Group("");
    final Map<String,Group> apps = new HashMap<>();
    final TreeMap<Long,Totals> chart = new TreeMap<>();
    long from = Long.MAX_VALUE, to = 0;
    TrafficReport(int period, int transport, int net, long today) {
        this.period=period; path=PATHS[transport]; network=NETWORKS[net]; this.today=today;
        first = period==1 ? today : period==2 ? today-6 : period==3 ? today-29 : -1;
        if (period==1) for (long h=today*24;h<today*24+24;h++) chart.put(h,new Totals());
        if (period==2 || period==3) for (long d=first;d<=today;d++) chart.put(d*24,new Totals());
    }
    void add(long hour, String pkg, String p, String n, long rx, long tx, long start, long end) {
        if ((period>=1 && period<=3 && hour >= (today+1)*24) || hour < first*24 || (!path.isEmpty() && !path.equals(p)) || (!network.isEmpty() && !network.equals(n))) return;
        from = Math.min(from,start); to = Math.max(to,end);
        apps.computeIfAbsent(pkg,Group::new).add(p,n,rx,tx);
        total.add(p,n,rx,tx);
        long bucket = hour<0 ? -1 : period==1 ? hour : hour/24*24;
        chart.computeIfAbsent(bucket, k->new Totals()).add(rx,tx);
    }
    String label(long bucket) {
        if (bucket < 0) return "older";
        return period==1 ? (bucket%24)+":00" : LocalDate.ofEpochDay(bucket/24).toString();
    }
    ArrayList<Group> ordered() {
        ArrayList<Group> list = new ArrayList<>(apps.values());
        list.sort((a,b) -> a.total()==b.total() ? a.pkg.compareTo(b.pkg) : Long.compare(b.total(),a.total()));
        return list;
    }
}
