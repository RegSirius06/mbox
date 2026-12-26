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
import android.widget.LinearLayout;
import android.widget.TextView;

/** Local policy only; the Go supervisor still owns every carrier transition. */
final class StabilitySettings {
    static final String ACTION_OFFER = "io.mbox.android.STABILITY_OFFER";
    private static final String CHANNEL = NotificationSettings.STABILITY_CHANNEL;
    private static final int ID = 1046;
    private StabilitySettings() {}

    static boolean active(Context c) {
        return c.getSharedPreferences("mbox-stability", Context.MODE_PRIVATE).getBoolean("active", false);
    }

    static boolean recommendations(Context c) {
        return c.getSharedPreferences("mbox-stability", Context.MODE_PRIVATE).getBoolean("recommendations", true);
    }

    static String description(Context c) {
        return active(c) ? UiLanguage.text(c, "Active · keep-alive", "Активный · keep-alive")
                : UiLanguage.text(c, "Passive · on demand", "Пассивный · по запросу");
    }

    static void cancelOffer(Context c) {
        try {
            NotificationManager manager = c.getSystemService(NotificationManager.class);
            if (manager != null) manager.cancel(ID);
        } catch (RuntimeException ignored) { /* Notification settings are advisory. */ }
    }

    static void set(Activity a, boolean enabled, Runnable done) {
        // Selecting the current mode must not consume an already posted offer.
        // Cancel the old offer before publishing a changed mode to the observer.
        if (active(a) != enabled) MBoxEventLog.event(a, enabled ? "USER_ACTIVE" : "USER_PASSIVE");
        if (active(a) != enabled) cancelOffer(a);
        a.getSharedPreferences("mbox-stability", Context.MODE_PRIVATE).edit().putBoolean("active", enabled).apply();
        done.run();
    }

    static void choose(Activity a, Runnable done) {
        int pad = Math.round(18 * a.getResources().getDisplayMetrics().density);
        LinearLayout content = new LinearLayout(a);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(pad, pad, pad, 0);

        TextView explanation = new TextView(a);
        explanation.setText(UiLanguage.text(a,
                "Passive: checks on demand. Active: periodic authenticated checks and background recovery. Active may increase battery and mobile data usage.",
                "Пассивный: проверки по запросу. Активный: периодические аутентифицированные проверки и фоновое восстановление. Это может увеличить расход батареи и мобильного трафика."));
        explanation.setTextSize(14);
        explanation.setTextColor(a.getColor(R.color.mbox_muted));
        content.addView(explanation);

        CheckBox advice = new CheckBox(a);
        advice.setText(UiLanguage.text(a, "Suggest a maintenance mode for my network",
                "Рекомендации по типу сети"));
        boolean[] adviceChoice = {recommendations(a)};
        advice.setChecked(adviceChoice[0]);
        advice.setOnCheckedChangeListener((button, checked) -> adviceChoice[0] = checked);
        Runnable saveAdvice = () -> {
            a.getSharedPreferences("mbox-stability", Context.MODE_PRIVATE)
                    .edit().putBoolean("recommendations", adviceChoice[0]).apply();
            MBoxEventLog.event(a, adviceChoice[0] ? "USER_ADVICE_ON" : "USER_ADVICE_OFF");
            if (!adviceChoice[0]) cancelOffer(a);
        };
        LinearLayout.LayoutParams adviceParams = new LinearLayout.LayoutParams(-1, -2);
        adviceParams.topMargin = pad / 2;
        content.addView(advice, adviceParams);

        new AlertDialog.Builder(a, R.style.MBoxDialog)
                .setTitle(UiLanguage.text(a, "Connection maintenance", "Поддержание соединения"))
                .setView(content)
                .setPositiveButton(UiLanguage.text(a, "Active", "Активный"), (d, w) -> {
                    saveAdvice.run();
                    set(a, true, done);
                })
                .setNegativeButton(UiLanguage.text(a, "Passive", "Пассивный"), (d, w) -> {
                    saveAdvice.run();
                    set(a, false, done);
                })
                .setNeutralButton(UiLanguage.text(a, "Save", "Сохранить"), (d, w) -> {
                    saveAdvice.run();
                    done.run();
                })
                .setOnCancelListener(d -> done.run()).show();
    }

    static void notifyOffer(Context c, boolean test) {
        if (test) {
            NotificationSettings.postTest(c, CHANNEL);
            return;
        }
        notifyOffer(c, false, true);
    }

    static boolean notifyOffer(Context c, boolean test, boolean toActive) {
        if (test) return NotificationSettings.postTest(c, CHANNEL);
        try {
            NotificationManager manager = c.getSystemService(NotificationManager.class);
            if (manager == null || !manager.areNotificationsEnabled() || !recommendations(c) || active(c) == toActive)
                return false;

            manager.createNotificationChannel(NotificationSettings.alertChannel(c, manager, CHANNEL));
            NotificationChannel channel = manager.getNotificationChannel(CHANNEL);
            if (channel == null || channel.getImportance() == NotificationManager.IMPORTANCE_NONE) return false;

            Intent intent = new Intent(c, MainActivity.class).setAction(ACTION_OFFER)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            PendingIntent open = PendingIntent.getActivity(c, 1046, intent,
                    PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);

            String title = toActive
                    ? UiLanguage.text(c, "Try Active maintenance", "Рекомендуем активный режим")
                    : UiLanguage.text(c, "Try Passive maintenance", "Рекомендуем пассивный режим");
            String message = toActive
                    ? UiLanguage.text(c,
                            "Connection instability detected on mobile data. Active maintenance may improve recovery, but can increase battery and data usage.",
                            "На мобильной сети обнаружена нестабильность соединения. Активный режим может ускорить восстановление, но увеличить расход батареи и трафика.")
                    : UiLanguage.text(c,
                            "Connected to Wi-Fi. Passive maintenance may reduce background activity and battery use.",
                            "Вы подключены к Wi-Fi. Пассивный режим может уменьшить фоновую активность и расход батареи.");

            Notification notification = new Notification.Builder(c, CHANNEL)
                    .setSmallIcon(R.drawable.ic_mbox_tile)
                    .setContentTitle(title)
                    .setContentText(message)
                    .setStyle(new Notification.BigTextStyle().bigText(message))
                    .setContentIntent(open)
                    .setAutoCancel(true)
                    .setPriority(Notification.PRIORITY_HIGH)
                    .setVisibility(Notification.VISIBILITY_PRIVATE)
                    .addAction(android.R.drawable.ic_popup_sync,
                            UiLanguage.text(c, "Review settings", "Настроить"), open)
                    .build();

            // The advice controller limits posting to one successful offer per network/mode episode.
            manager.cancel(ID);
            manager.notify(ID, notification);
            MBoxEventLog.event(c, toActive ? "STABILITY_OFFER_POSTED_ACTIVE" : "STABILITY_OFFER_POSTED_PASSIVE");
            return true;
        } catch (RuntimeException ignored) {
            MBoxEventLog.event(c, "STABILITY_OFFER_POST_FAILED");
            return false;
        }
    }
}
