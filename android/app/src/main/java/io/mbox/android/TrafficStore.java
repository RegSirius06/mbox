package io.mbox.android;

import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

/** Single DB writer, coalesced counters. No I/O while the packet thread holds the monitor. */
final class TrafficStore extends SQLiteOpenHelper {
    static final ScheduledThreadPoolExecutor IO = new ScheduledThreadPoolExecutor(1);
    private static volatile TrafficStore instance;
    private static Map<String,Bucket> pending = new HashMap<>();
    private static boolean scheduled, running;
    private static long hour, lastClock;
    private static int generation;
    static volatile boolean failed;
    private long compacted;
    private static final String COLUMNS = "scope,hour,app,path,net,rx,tx,first,last";
    private static final String SEED = "INSERT OR IGNORE INTO usage("+COLUMNS+") VALUES(?,?,?,?,?,0,0,?,?)";
    private static final String ADD = "UPDATE usage SET rx=rx+?,tx=tx+?,first=min(first,?),last=max(last,?) "
            + "WHERE scope=? AND hour=? AND app=? AND path=? AND net=?";

    private static class Bucket {
        final String pkg, path, net;
        final long stamp;
        long rx, tx, first, last;
        Bucket(String pkg, String path, String net, long now) {
            this.pkg=pkg; this.path=path; this.net=net;
            stamp=hour; first=last=now;
        }
    }
    private TrafficStore(Context c) { super(c.getApplicationContext(), "traffic.db", null, 1); }
    private static TrafficStore get(Context c) {
        if (instance == null) instance = new TrafficStore(c);
        return instance;
    }
    @Override public void onCreate(SQLiteDatabase db) {
        db.execSQL("CREATE TABLE usage(scope INTEGER, hour INTEGER, app TEXT, path TEXT, net TEXT,"
                +"rx INTEGER, tx INTEGER, first INTEGER, last INTEGER, PRIMARY KEY(scope,hour,app,path,net)) WITHOUT ROWID");
    }
    @Override public void onUpgrade(SQLiteDatabase db,int before,int after) {
        throw new IllegalStateException("Unsupported traffic schema");
    }
    static synchronized void start(Context c) {
        if (running) return;
        running = true;
        generation++;
        Context app=c.getApplicationContext();
        IO.execute(() -> {
            try { get(app).getWritableDatabase().delete("usage", "scope=1", null); }
            catch (RuntimeException error) { failed=true; }
        });
    }
    static synchronized void finish() {
        running=false;
        flushAsync();
    }
    private static Bucket recent;
    static synchronized void record(String app, String path, String net, boolean down, int bytes) {
        if (!running || bytes<=0) return;
        long now = System.currentTimeMillis();
        if (Math.abs(now-lastClock)>=1000) {
            LocalDateTime t = LocalDateTime.now();
            hour=t.toLocalDate().toEpochDay()*24+t.getHour();
            lastClock=now;
        }
        if (recent==null || recent.stamp!=hour || !recent.pkg.equals(app) ||
                !recent.path.equals(path) || !recent.net.equals(net)) {
            String key = hour+"/"+path+"/"+net+"/"+app;
            recent = pending.get(key);
            if (recent==null) {
                if (pending.size() >= 4096) { failed=true; return; }
                recent = new Bucket(app,path,net,now);
                pending.put(key,recent);
            }
        }
        if (down) recent.rx+=bytes; else recent.tx+=bytes;
        recent.last = now;
        if (!scheduled) {
            scheduled=true;
            IO.schedule(() -> {
                synchronized (TrafficStore.class) { scheduled=false; flushAsync(); }
            },30,TimeUnit.SECONDS);
        }
    }
    private static void flushAsync() {
        if (pending.isEmpty()) return;
        Map<String,Bucket> batch=pending;
        int epoch=generation;
        pending=new HashMap<>(); recent=null;
        IO.execute(() -> {
            try { instance.persist(batch); }
            catch (RuntimeException error) {
                synchronized (TrafficStore.class) {
                    failed=true;
                    if (generation!=epoch) return;
                    for (String key : batch.keySet()) {
                        Bucket value=batch.get(key), existing=pending.get(key);
                        if (existing==null && pending.size()<4096) pending.put(key,value);
                        else if (existing!=null) {
                            existing.rx+=value.rx; existing.tx+=value.tx;
                            existing.first=Math.min(existing.first,value.first);
                        }
                    }
                }
            }
        });
    }
    private void persist(Map<String,Bucket> batch) {
        SQLiteDatabase db=getWritableDatabase();
        long day=LocalDate.now().toEpochDay();
        db.beginTransaction();
        try {
            for (Bucket b : batch.values()) for (int scope=0;scope<=1;scope++) {
                db.execSQL(SEED,new Object[]{scope,b.stamp,b.pkg,b.path,b.net,b.first,b.last});
                db.execSQL(ADD,new Object[]{b.rx,b.tx,b.first,b.last,scope,b.stamp,b.pkg,b.path,b.net});
            }
            if (compacted!=day) {
                // Collapse old hours to days, then retain one older total per dimension.
                fold(db,(day-29)*24, "-1", "hour>=0");
                fold(db,day*24,"(hour/24)*24","hour>0 AND hour%24<>0");
            }
            db.setTransactionSuccessful();
        } finally { db.endTransaction(); }
        compacted=day;
    }
    private void fold(SQLiteDatabase db,long before,String into,String where) {
        String filter = "hour<"+before;
        if (!into.equals("-1")) filter += " AND hour>=0";
        db.execSQL("INSERT OR REPLACE INTO usage SELECT scope,"+into+",app,path,net,sum(rx),sum(tx),min(first),max(last) "
                +"FROM usage WHERE "+filter+" GROUP BY scope,2,app,path,net");
        db.delete("usage",where+" AND "+filter,null);
    }

    interface Result { void accept(TrafficReport report); }
    static synchronized void read(Context c, int period, int path, int net, Result callback) {
        flushAsync();
        Context app=c.getApplicationContext();
        IO.execute(() -> {
            TrafficReport r=new TrafficReport(period,path,net,LocalDate.now().toEpochDay());
            try (Cursor rows=get(app).getReadableDatabase().rawQuery(
                    "SELECT "+COLUMNS+" FROM usage WHERE scope=? AND hour>=?",
                    new String[]{period==0?"1":"0",Long.toString(r.first*24)})) {
                while (rows.moveToNext()) r.add(rows.getLong(1),rows.getString(2),rows.getString(3),
                        rows.getString(4),rows.getLong(5),rows.getLong(6),rows.getLong(7),rows.getLong(8));
            } catch (RuntimeException e) { failed=true; callback.accept(null); return; }
            callback.accept(r);
        });
    }
    static synchronized void clear(Context c,Runnable done) {
        pending.clear(); recent=null; generation++;
        Context app=c.getApplicationContext();
        IO.execute(() -> {
            try {
                get(app).getWritableDatabase().delete("usage",null,null);
                TrafficProvider.clear(app);
                failed=false;
            } catch (RuntimeException error) { failed=true; }
            done.run();
        });
    }
}
