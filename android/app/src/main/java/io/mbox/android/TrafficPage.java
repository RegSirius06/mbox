package io.mbox.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

final class TrafficPage {
    private static final int SAVE = 1062;
    private final MainActivity a;
    private final LinearLayout content, list;
    private final TextView summary, axis;
    private final Chart chart;
    private final String[][] choices;
    private final int[] selected={1,0,0};
    private final Map<String,TextView> rows=new HashMap<>();
    private TrafficReport report;
    private int request;
    private String tr(String en,String ru) { return UiLanguage.text(a,en,ru); }
    static void show(MainActivity activity) { new TrafficPage(activity); }

    private TrafficPage(MainActivity activity) {
        a=activity;
        content=a.openPage(tr("Traffic statistics","Статистика трафика"),
                tr("App payload inside the VPN · local time","Данные приложений внутри VPN · местное время"),
                MainActivity.Page.TRAFFIC);
        choices=new String[][]{
                {tr("Session","Сессия"),tr("Today","Сегодня"),tr("Last 7 days","7 дней"),tr("Last 30 days","30 дней"),tr("All time","Всё время")},
                {tr("All paths","Все транспорты"),"QUIC","HTTPS"},
                {tr("All networks","Все сети"),"Wi-Fi",tr("Mobile","Мобильная"),tr("Other","Другая")}
        };
        for (int i=0;i<choices.length;i++) {
            final int k=i;
            Button b=a.guideActionButton(choices[k][selected[k]],false);
            MainActivity.animatePress(b);
            b.setOnClickListener(v -> {
                String[] labels=choices[k].clone();
                if (k==2) labels[3]=tr("Other · Ethernet or an unidentified network",
                        "Другая · Ethernet или сеть, тип которой Android не определил");
                new AlertDialog.Builder(a,R.style.MBoxDialog)
                    .setSingleChoiceItems(labels,selected[k],(d,index)->{
                        d.dismiss(); selected[k]=index; b.setText(choices[k][index]); reload();
                    }).show();
            });
            LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(-1,-2);
            if (i>0) params.topMargin=a.dp(12);
            content.addView(b,params);
        }
        summary=text(17); content.addView(summary);
        chart=new Chart(); content.addView(chart,new LinearLayout.LayoutParams(-1,a.dp(100)));
        axis=text(12); content.addView(axis);
        list=new LinearLayout(a); list.setOrientation(LinearLayout.VERTICAL); content.addView(list);
        a.addPageAction(content,tr("Export JSON","Экспорт JSON"),
                tr("Save or share the selected period","Сохранить или отправить выбранный период"),this::export);
        a.addPageAction(content,tr("Clear statistics","Очистить статистику"),
                tr("Delete all periods","Удалить данные за все периоды"),()-> new AlertDialog.Builder(a,R.style.MBoxDialog)
                .setTitle(tr("Delete all traffic statistics?","Удалить всю статистику трафика?"))
                .setNegativeButton(a.ui("Cancel"),null)
                .setPositiveButton(a.ui("Clear"),(d,w)->TrafficStore.clear(a,()->a.handler.post(this::reload))).show());
        content.post(this::refresh);
    }

    private void refresh() {
        if (!content.isAttachedToWindow()) return;
        if (content.isShown() && content.hasWindowFocus()) reload();
        content.postDelayed(this::refresh,5000);
    }
    private void reload() {
        final int id=++request;
        TrafficStore.read(a,selected[0],selected[1],selected[2],result->a.handler.post(()->{
            if (request!=id || !content.isAttachedToWindow()) return;
            report=result;
            if (result==null) { summary.setText(tr("Storage error","Ошибка хранилища")); return; }
            render();
        }));
    }
    private TextView text(int size) {
        TextView t=new TextView(a);
        t.setTextColor(a.getColor(R.color.mbox_text)); t.setTextSize(size);
        t.setPadding(a.dp(8),a.dp(12),a.dp(8),a.dp(12));
        return t;
    }
    private static String bytes(long n) {
        double value=n;
        String[] units={"B","KiB","MiB","GiB","TiB","PiB"};
        int i=0;
        while (value>=1024 && i<units.length-1) { value/=1024; i++; }
        return i==0 ? n+" B" : String.format(Locale.getDefault(),"%.2f %s",value,units[i]);
    }
    private String detail(TrafficReport.Group g) {
        return tr("Total  ","Всего  ")+bytes(g.total())+"\n↓ "+bytes(g.rx)+"     ↑ "+bytes(g.tx)
                +"\nQUIC "+bytes(g.bytes("QUIC"))+"   HTTPS "+bytes(g.bytes("HTTPS"))
                +"\nWi-Fi "+bytes(g.bytes("WIFI"))+"   "+choices[2][2]+" "+bytes(g.bytes("MOBILE"))
                +"\n"+choices[2][3]+" "+bytes(g.bytes("OTHER"));
    }
    private String name(String pkg) {
        if (pkg.isEmpty()) return tr("Unknown","Не определено");
        try {
            PackageManager pm=a.getPackageManager();
            return pm.getApplicationLabel(pm.getApplicationInfo(pkg,0)).toString();
        } catch (Exception missing) { return pkg; }
    }
    private String tick(long t) { return t<0 ? tr("Earlier","Ранее") : report.label(t); }
    private void render() {
        String warning=TrafficStore.failed ? tr("Incomplete data · storage error\n","Данные неполные · ошибка записи\n") : "";
        summary.setText(warning+(report.apps.isEmpty() ? tr("No traffic in this period","За этот период данных нет") : detail(report.total)));
        chart.invalidate();
        long max=0;
        for (TrafficReport.Totals b:report.chart.values()) max=Math.max(max,b.total());
        axis.setText(max==0 ? "" : tick(report.chart.firstKey())+" — "+tick(report.chart.lastKey())
                +tr(" · Peak "," · Пик ")+bytes(max)+tr(" · ↓ received  ↑ sent"," · ↓ принято  ↑ отправлено"));
        rows.keySet().removeIf(pkg->{
            if (report.apps.containsKey(pkg)) return false;
            list.removeView(rows.get(pkg)); return true;
        });
        int index=0;
        for (TrafficReport.Group g:report.ordered()) {
            String key=g.pkg;
            TextView row=rows.get(key);
            if (row==null) {
                row=text(16);
                rows.put(key,row);
                try {
                    Drawable icon=key.isEmpty() ? a.getDrawable(android.R.drawable.ic_menu_help)
                            : a.getPackageManager().getApplicationIcon(key);
                    icon.setBounds(0,0,a.dp(34),a.dp(34));
                    row.setCompoundDrawablesRelative(icon,null,null,null);
                    row.setCompoundDrawablePadding(a.dp(12));
                } catch (Exception ignored) { }
                MainActivity.animatePress(row);
                row.setOnClickListener(v->{
                    if (report==null || !report.apps.containsKey(key)) return;
                    new AlertDialog.Builder(a,R.style.MBoxDialog).setTitle(name(key))
                            .setMessage(key+"\n"+detail(report.apps.get(key))).setPositiveButton("OK",null).show();
                });
            }
            if (list.indexOfChild(row)!=index) { list.removeView(row); list.addView(row,index); }
            String label=name(key)+"\n"+bytes(g.total())+String.format(Locale.getDefault(),"   %.1f%%",100.0*g.total()/report.total.total());
            if (!label.contentEquals(row.getText())) row.setText(label);
            index++;
        }
    }
    private final class Chart extends View {
        private final Paint bar=new Paint(Paint.ANTI_ALIAS_FLAG);
        Chart() { super(a); }
        @Override protected void onDraw(Canvas canvas) {
            if (report==null || report.chart.isEmpty()) return;
            long max=1;
            for (TrafficReport.Totals t:report.chart.values()) max=Math.max(max,t.total());
            float width=getWidth()/(float)report.chart.size(), gap=Math.min(width*.12f,a.dp(3));
            float x=0, h=getHeight();
            for (TrafficReport.Totals t:report.chart.values()) {
                bar.setColor(a.getColor(R.color.mbox_accent));
                canvas.drawRoundRect(x+gap,h-h*t.total()/max,x+width-gap,h,gap,gap,bar);
                x+=width;
            }
        }
    }
    private JSONObject counters(TrafficReport.Totals t) throws Exception {
        return new JSONObject().put("rx_bytes",t.rx).put("tx_bytes",t.tx).put("total_bytes",t.total());
    }
    private JSONObject group(TrafficReport.Group g) throws Exception {
        JSONArray dimensions=new JSONArray();
        for (Map.Entry<String,TrafficReport.Totals> e:g.split.entrySet()) {
            String[] key=e.getKey().split("/");
            dimensions.put(counters(e.getValue()).put("transport",key[0]).put("network",key[1]));
        }
        return counters(g).put("breakdown",dimensions);
    }
    private byte[] json(TrafficReport r) throws Exception {
        JSONArray apps=new JSONArray(), series=new JSONArray();
        for (TrafficReport.Group g:r.ordered())
            apps.put(group(g).put("package",g.pkg.isEmpty()?JSONObject.NULL:g.pkg).put("name",name(g.pkg)));
        for (Map.Entry<Long,TrafficReport.Totals> e:r.chart.entrySet())
            series.put(counters(e.getValue()).put("local_time",r.label(e.getKey())));
        return new JSONObject().put("format_version",1).put("generated_utc",Instant.now().toString())
                .put("period",TrafficReport.PERIODS[r.period]).put("local_date",LocalDate.ofEpochDay(r.today).toString())
                .put("first_sample_utc",r.to==0?JSONObject.NULL:Instant.ofEpochMilli(r.from).toString())
                .put("last_sample_utc",r.to==0?JSONObject.NULL:Instant.ofEpochMilli(r.to).toString())
                .put("network_filter",r.network).put("transport_filter",r.path)
                .put("incomplete",TrafficStore.failed).put("summary",group(r.total))
                .put("apps",apps).put("series",series).toString(2).getBytes(StandardCharsets.UTF_8);
    }
    private void export() {
        new AlertDialog.Builder(a,R.style.MBoxDialog)
                .setMessage(tr("The file can reveal installed app names and packages.",
                        "Файл может содержать имена и пакеты установленных приложений."))
                .setNegativeButton(a.ui("Cancel"),null)
                .setNeutralButton(tr("Share","Отправить"),(d,w)->prepare(true))
                .setPositiveButton(tr("Save","Сохранить"),(d,w)->prepare(false)).show();
    }
    private void prepare(boolean share) {
        TrafficStore.read(a,selected[0],selected[1],selected[2],r->{
            try {
                Uri uri=TrafficProvider.create(a,json(r));
                a.handler.post(()->{
                    if (!content.isAttachedToWindow()) return;
                    try {
                        if (share) {
                            Intent send=new Intent(Intent.ACTION_SEND).setType("application/json")
                                    .putExtra(Intent.EXTRA_STREAM,uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                            send.setClipData(ClipData.newRawUri("MBox",uri));
                            a.startActivity(Intent.createChooser(send,null));
                        } else {
                            a.getSharedPreferences("traffic-export",0).edit().putString("file",uri.toString()).apply();
                            Intent save=new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/json")
                                    .addCategory(Intent.CATEGORY_OPENABLE)
                                    .putExtra(Intent.EXTRA_TITLE,"mbox-traffic-stats-"+LocalDate.now()+".json");
                            a.startActivityForResult(save,SAVE);
                        }
                    } catch (RuntimeException e) { message(a,false); }
                });
            } catch (Exception e) { message(a,false); }
        });
    }
    static boolean onResult(MainActivity a,int request,int result,Intent data) {
        if (request!=SAVE) return false;
        android.content.SharedPreferences prefs=a.getSharedPreferences("traffic-export",0);
        String file=prefs.getString("file","");
        prefs.edit().remove("file").apply();
        if (result==Activity.RESULT_OK && data!=null && data.getData()!=null) TrafficStore.IO.execute(()->{
            try (InputStream input=a.getContentResolver().openInputStream(Uri.parse(file));
                 OutputStream out=a.getContentResolver().openOutputStream(data.getData(),"wt")) {
                byte[] buffer=new byte[8192];
                int n;
                while ((n=input.read(buffer))!=-1) out.write(buffer,0,n);
                out.flush();
            } catch (Exception e) { message(a,false); return; }
            message(a,true);
        });
        return true;
    }
    private static void message(MainActivity a,boolean success) {
        a.handler.post(()->Toast.makeText(a,success ? UiLanguage.text(a,"Saved","Сохранено")
                : UiLanguage.text(a,"Export failed","Ошибка экспорта"),Toast.LENGTH_LONG).show());
    }
}
