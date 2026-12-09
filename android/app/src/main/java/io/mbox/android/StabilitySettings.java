package io.mbox.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.widget.CheckBox;

/** Local policy only; the Go supervisor still owns every carrier transition. */
final class StabilitySettings {
    static final String ACTION_OFFER = "io.mbox.android.STABILITY_OFFER";
    private static final String CHANNEL = "mbox-stability";
    private static final int ID = 1046;
    private StabilitySettings() {}
    static boolean active(Context c) {
        return c.getSharedPreferences("mbox-stability", Context.MODE_PRIVATE).getBoolean("active",true);
    }
    static String description(Context c) {
        return active(c) ? UiLanguage.text(c,"Active · keep-alive","Активный · keep-alive")
                : UiLanguage.text(c,"Passive · on demand","Пассивный · по запросу");
    }
    static boolean recommendations(Context c) {
        return c.getSharedPreferences("mbox-stability", Context.MODE_PRIVATE).getBoolean("recommendations",true);
    }
    static void cancelOffer(Context c) {
        try {
            NotificationManager manager = c.getSystemService(NotificationManager.class);
            if (manager != null) manager.cancel(ID);
        } catch (RuntimeException ignored) { /* Notification settings are advisory. */ }
    }
    static void set(Activity a, boolean enabled, Runnable done) {
        a.getSharedPreferences("mbox-stability",Context.MODE_PRIVATE).edit().putBoolean("active",enabled).apply();
        cancelOffer(a);
        done.run();
    }
    static void choose(Activity a, Runnable done) {
        CheckBox advice = new CheckBox(a);
        advice.setText(UiLanguage.text(a,"Suggest a maintenance mode for my network","Рекомендации по типу сети"));
        advice.setChecked(recommendations(a));
        advice.setOnCheckedChangeListener((button, checked) -> {
            a.getSharedPreferences("mbox-stability",Context.MODE_PRIVATE).edit().putBoolean("recommendations",checked).apply();
            if (!checked) cancelOffer(a);
        });
        new AlertDialog.Builder(a,R.style.MBoxDialog)
                .setTitle(UiLanguage.text(a,"Connection maintenance","Поддержание соединения"))
                .setMessage(UiLanguage.text(a,
                        "Passive: checks on demand. Active: periodic authenticated checks and background recovery. Active may increase battery and mobile data usage.",
                        "Пассивный: проверки по запросу. Активный: периодические аутентифицированные проверки и фоновое восстановление. Это может увеличить расход батареи и мобильного трафика."))
                .setView(advice)
                .setPositiveButton(UiLanguage.text(a,"Active","Активный"),(d,w) -> set(a,true,done))
                .setNegativeButton(UiLanguage.text(a,"Passive","Пассивный"),(d,w) -> set(a,false,done))
                .setNeutralButton(UiLanguage.text(a,"Cancel","Отмена"),(d,w) -> done.run())
                .setOnCancelListener(d -> done.run()).show();
    }
    static void notifyOffer(Context c, boolean test) {
        notifyOffer(c,test,true);
    }
    static void notifyOffer(Context c, boolean test, boolean toActive) {
        try {
            NotificationManager manager = c.getSystemService(NotificationManager.class);
            if (manager == null || !manager.areNotificationsEnabled()) return;
            android.content.SharedPreferences p = c.getSharedPreferences("mbox-stability",Context.MODE_PRIVATE);
            long now = System.currentTimeMillis();
            String key = toActive ? "last_offer" : "last_wifi_offer";
            long last = p.getLong(key,0), cooldown = toActive ? 86_400_000L : 1_800_000L;
            if (!test && (!recommendations(c) || active(c) == toActive ||
                    (last > 0 && now >= last && now-last < cooldown))) return;
            manager.createNotificationChannel(new NotificationChannel(CHANNEL,
                    UiLanguage.text(c,"Connection stability","Стабильность соединения"),NotificationManager.IMPORTANCE_HIGH));
            Intent i = new Intent(c,MainActivity.class).setAction(ACTION_OFFER)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            PendingIntent open = PendingIntent.getActivity(c,1046,i,PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
            String title = test ? UiLanguage.text(c,"MBox: stability test","MBox: тест уведомления")
                    : toActive ? UiLanguage.text(c,"Try Active maintenance","Рекомендуем активный режим")
                    : UiLanguage.text(c,"Try Passive maintenance","Рекомендуем пассивный режим");
            String message = toActive ? UiLanguage.text(c,
                    "Frequent reconnections on mobile data. Active maintenance may help, but can increase battery and data usage.",
                    "Частые переподключения в мобильной сети. Активный режим может повысить стабильность, но увеличить расход батареи и трафика.")
                    : UiLanguage.text(c,"Connected to Wi-Fi. Passive maintenance may reduce background traffic and battery use.",
                    "Вы подключены к Wi-Fi. Пассивный режим может уменьшить фоновый трафик и расход батареи.");
            manager.notify(ID,new Notification.Builder(c,CHANNEL).setSmallIcon(R.drawable.ic_mbox_tile)
                    .setContentTitle(title).setOnlyAlertOnce(true)
                    .setContentText(message).setStyle(new Notification.BigTextStyle().bigText(message))
                    .setContentIntent(open).setAutoCancel(true).setVisibility(Notification.VISIBILITY_PRIVATE)
                    .addAction(android.R.drawable.ic_popup_sync,UiLanguage.text(c,"Review settings","Настроить"),open).build());
            if (!test) p.edit().putLong(key,now).apply();
        } catch (RuntimeException ignored) { /* Notifications may be denied by Android. */ }
    }
}
