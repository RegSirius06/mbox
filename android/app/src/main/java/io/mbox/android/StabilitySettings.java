package io.mbox.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;

/** Local policy only; the Go supervisor still owns every carrier transition. */
final class StabilitySettings {
    static final String ACTION_OFFER = "io.mbox.android.STABILITY_OFFER";
    private static final String CHANNEL = "mbox-stability";
    private static final int ID = 1046;
    private StabilitySettings() {}
    static boolean active(Context c) {
        return c.getSharedPreferences("mbox-stability", Context.MODE_PRIVATE).getBoolean("active",false);
    }
    static String description(Context c) {
        return active(c) ? UiLanguage.text(c,"Active · keep-alive","Активный · keep-alive")
                : UiLanguage.text(c,"Passive · on demand","Пассивный · по запросу");
    }
    static void set(Activity a, boolean enabled, Runnable done) {
        a.getSharedPreferences("mbox-stability",Context.MODE_PRIVATE).edit().putBoolean("active",enabled).apply();
        NotificationManager manager = a.getSystemService(NotificationManager.class);
        if (manager != null) manager.cancel(ID);
        done.run();
    }
    static void choose(Activity a, Runnable done) {
        new AlertDialog.Builder(a,R.style.MBoxDialog)
                .setTitle(UiLanguage.text(a,"Connection maintenance","Поддержание соединения"))
                .setMessage(UiLanguage.text(a,
                        "Passive: checks on demand. Active: periodic authenticated checks and background recovery. Active may increase battery and mobile data usage.",
                        "Пассивный: проверки по запросу. Активный: периодические аутентифицированные проверки и фоновое восстановление. Это может увеличить расход батареи и мобильного трафика."))
                .setPositiveButton(UiLanguage.text(a,"Active","Активный"),(d,w) -> set(a,true,done))
                .setNegativeButton(UiLanguage.text(a,"Passive","Пассивный"),(d,w) -> set(a,false,done))
                .setNeutralButton(UiLanguage.text(a,"Cancel","Отмена"),(d,w) -> done.run())
                .setOnCancelListener(d -> done.run()).show();
    }
    static void notifyOffer(Context c, boolean test) {
        NotificationManager manager = c.getSystemService(NotificationManager.class);
        if (manager == null || !manager.areNotificationsEnabled()) return;
        android.content.SharedPreferences p = c.getSharedPreferences("mbox-stability",Context.MODE_PRIVATE);
        long now = System.currentTimeMillis();
        if (!test && (active(c) || now-p.getLong("last_offer",0) < 86_400_000L)) return;
        manager.createNotificationChannel(new NotificationChannel(CHANNEL,
                UiLanguage.text(c,"Connection stability","Стабильность соединения"),NotificationManager.IMPORTANCE_DEFAULT));
        Intent i = new Intent(c,MainActivity.class).setAction(ACTION_OFFER)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent open = PendingIntent.getActivity(c,1046,i,PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        String message = UiLanguage.text(c,"Frequent reconnections. Active maintenance may help, but can increase battery and data usage.",
                "Частые переподключения. Активное поддержание может помочь, но увеличить расход батареи и трафика.");
        try {
            manager.notify(ID,new Notification.Builder(c,CHANNEL).setSmallIcon(R.drawable.ic_mbox_tile)
                    .setContentTitle(UiLanguage.text(c,test ? "MBox: stability test" : "MBox: unstable connection",test ? "MBox: тест уведомления" : "MBox: нестабильное соединение"))
                    .setContentText(message).setStyle(new Notification.BigTextStyle().bigText(message))
                    .setContentIntent(open).setAutoCancel(true).setVisibility(Notification.VISIBILITY_PRIVATE)
                    .addAction(android.R.drawable.ic_popup_sync,UiLanguage.text(c,"Review settings","Настроить"),open).build());
            if (!test) p.edit().putLong("last_offer",now).apply();
        } catch (RuntimeException ignored) { /* Notifications may be denied by Android. */ }
    }
}
