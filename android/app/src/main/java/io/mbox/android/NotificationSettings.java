package io.mbox.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.Context;
import android.content.Intent;
import android.media.AudioAttributes;
import android.media.RingtoneManager;
import android.net.Uri;
import android.provider.Settings;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Local notification setup. No VPN lifecycle changes or OEM-private APIs. */
final class NotificationSettings {
    static final String STATUS_CHANNEL = "mbox-vpn";
    static final String STABILITY_CHANNEL = "mbox-stability-v2";
    static final String RECOVERY_CHANNEL = "mbox-recovery-v2";
    private static final String STATUS = STATUS_CHANNEL, STABILITY = STABILITY_CHANNEL, RECOVERY = RECOVERY_CHANNEL;
    private static final String TEST_TAG = "mbox-banner-test";
    private static final int TEST_ID = 1;
    private NotificationSettings() {}

    private static String label(Context c, String channel) {
        if (STABILITY.equals(channel)) return UiLanguage.text(c, "Connection stability alerts", "Рекомендации по стабильности");
        if (RECOVERY.equals(channel)) return UiLanguage.text(c, "MBox recovery alerts", "Предупреждения о восстановлении MBox");
        return "MBox VPN";
    }

    // Preserve all existing settings, including deliberate silence or blocking.
    // Android does not allow upgrading an existing channel's importance.
    static NotificationChannel alertChannel(Context c, NotificationManager manager, String id) {
        if (!STABILITY.equals(id) && !RECOVERY.equals(id)) throw new IllegalArgumentException("Not an alert channel");
        NotificationChannel existing = manager.getNotificationChannel(id);
        if (existing != null) return existing;
        NotificationChannel channel = new NotificationChannel(id, label(c, id), NotificationManager.IMPORTANCE_HIGH);
        channel.enableVibration(true);
        channel.setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION),
                new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build());
        return channel;
    }

    static void ensureStatusChannel(NotificationManager manager) {
        if (manager.getNotificationChannel(STATUS) != null) return;
        NotificationChannel channel = new NotificationChannel(STATUS, "MBox VPN", NotificationManager.IMPORTANCE_LOW);
        channel.setShowBadge(false);
        manager.createNotificationChannel(channel);
    }

    private static void ensureChannels(Context c, NotificationManager manager) {
        ensureStatusChannel(manager);
        for (String id : new String[]{STABILITY, RECOVERY}) {
            if (manager.getNotificationChannel(id) == null) manager.createNotificationChannel(alertChannel(c, manager, id));
        }
    }

    private static String status(Context c, NotificationChannel channel, boolean enabled, boolean alert) {
        if (!enabled || channel == null || channel.getImportance() == NotificationManager.IMPORTANCE_NONE)
            return UiLanguage.text(c, "Disabled or unavailable", "Отключено или недоступно");
        String priority = channel.getImportance() >= NotificationManager.IMPORTANCE_HIGH
                ? UiLanguage.text(c, "High priority", "Высокий приоритет")
                : channel.getImportance() == NotificationManager.IMPORTANCE_DEFAULT
                        ? UiLanguage.text(c, "Normal priority (3)", "Обычный приоритет (3)")
                        : UiLanguage.text(c, "Low priority", "Низкий приоритет") + " (" + channel.getImportance() + ")";
        if (!alert) return priority;
        String sound = channel.getSound() != null ? UiLanguage.text(c, "sound on", "звук вкл.") : UiLanguage.text(c, "sound off", "звук выкл.");
        String vibration = channel.shouldVibrate() ? UiLanguage.text(c, "vibration on", "вибрация вкл.") : UiLanguage.text(c, "vibration off", "вибрация выкл.");
        String detail = priority + " · " + sound + " · " + vibration;
        return channel.getImportance() < NotificationManager.IMPORTANCE_HIGH
                ? detail + "\n" + UiLanguage.text(c, "Banner may be suppressed", "Баннер может не появиться")
                : detail + "\n" + UiLanguage.text(c, "Test banner to confirm", "Проверьте появление баннера");
    }

    private static void showRecoveryGraceDialog(MainActivity a) {
        final int[] values = {1, 5, 15, 30};
        final String[] options = new String[values.length];
        for (int i = 0; i < values.length; i++) options[i] = values[i] + UiLanguage.text(a, " min", " мин");
        int current = MBoxVpnService.recoveryGraceMinutes(a);
        int selected = 2;
        for (int i = 0; i < values.length; i++) {
            if (values[i] == current) selected = i;
        }
        new AlertDialog.Builder(a, R.style.MBoxDialog)
                .setTitle(UiLanguage.text(a, "Recovery grace", "Ожидание восстановления"))
                .setSingleChoiceItems(options, selected, (dialog, index) -> {
                    MBoxVpnService.setRecoveryGraceMinutes(a, values[index]);
                    MBoxEventLog.event(a, "USER_GRACE_MIN_" + values[index]);
                    dialog.dismiss();
                    show(a);
                })
                .setNegativeButton(a.ui("Cancel"), null)
                .show();
    }

    static void show(MainActivity a) {
        LinearLayout content = a.openPage(UiLanguage.text(a, "Notifications", "Уведомления"),
                UiLanguage.text(a, "Choose how MBox alerts you. Changes are applied by Android, without restarting the VPN.",
                        "Настройте уведомления MBox. Изменения применяются Android без перезапуска VPN."), MainActivity.Page.NOTIFICATIONS);
        a.addPageAction(content, UiLanguage.text(a, "Recovery grace", "Задержка предупреждения"),
                MBoxVpnService.recoveryGraceMinutes(a) + UiLanguage.text(a,
                        " min · Only delays the offline alert. Recovery continues.",
                        " мин · Только задержка уведомления об отсутствии связи. Восстановление продолжается."),
                () -> showRecoveryGraceDialog(a));
        try {
            NotificationManager manager = a.getSystemService(NotificationManager.class);
            if (manager == null) { unavailable(a); return; }
            ensureChannels(a, manager);
            boolean enabled = manager.areNotificationsEnabled();
            StringBuilder levels = new StringBuilder(enabled ? "ON" : "OFF");
            for (String id : new String[]{STATUS, STABILITY, RECOVERY}) {
                NotificationChannel ch = manager.getNotificationChannel(id);
                levels.append('_').append(ch == null ? "NA" : ch.getImportance());
            }
            String current = levels.toString();
            android.content.SharedPreferences prefs = a.getSharedPreferences("mbox-stability", Context.MODE_PRIVATE);
            String prior = prefs.getString("notification_levels", null);
            if (!current.equals(prior)) {
                if (prior != null) MBoxEventLog.event(a, "ANDROID_NOTIFICATION_LEVELS_" + current);
                prefs.edit().putString("notification_levels", current).apply();
            }
            section(a, content, "Permissions", "Разрешения");
            a.addPageAction(content, UiLanguage.text(a, "App notifications", "Уведомления приложения"),
                    UiLanguage.text(a, enabled ? "Allowed · open Android settings" : "Not allowed · enable in Android settings",
                            enabled ? "Разрешены · открыть настройки Android" : "Не разрешены · включить в настройках Android"), () -> openSettings(a, null));
            section(a, content, "Notification channels", "Категории уведомлений");
            channelCard(a, content, manager, STATUS, enabled, false,
                    "VPN status", "Статус VPN", "Persistent connection status. If the launcher shows a count, tap here and disable the badge if available.", "Постоянный статус соединения. Если на значке есть цифра, нажмите здесь и отключите индикатор, если Android это позволяет.");
            channelCard(a, content, manager, STABILITY, enabled, true,
                    "Connection stability", "Стабильность соединения", "Suggestions to switch between Active and Passive.", "Рекомендации по переходу между активным и пассивным режимами.");
            channelCard(a, content, manager, RECOVERY, enabled, true,
                    "Recovery warnings", "Предупреждения о восстановлении", "Alerts when the VPN has been unavailable for a long time.", "Предупреждения при длительном отсутствии связи.");
            section(a, content, "Banner tests", "Проверка баннеров");
            a.addPageAction(content, UiLanguage.text(a, "Test recommendation banner", "Проверить баннер рекомендации"),
                    UiLanguage.text(a, "Send a local test on the stability channel.", "Отправить тестовое уведомление о стабильности."), () -> testBanner(a, STABILITY));
            a.addPageAction(content, UiLanguage.text(a, "Test recovery warning banner", "Проверить баннер потери связи"),
                    UiLanguage.text(a, "Send a local test on the recovery channel.", "Отправить тестовое предупреждение о восстановлении."), () -> testBanner(a, RECOVERY));
            section(a, content, "Help", "Помощь");
            a.addPageAction(content, UiLanguage.text(a, "Floating notifications", "Всплывающие уведомления"),
                    UiLanguage.text(a, "What to do if a notification banner does not appear.", "Что делать, если баннер уведомления не появляется."), () -> help(a));
        } catch (RuntimeException unavailable) { unavailable(a); }
    }

    private static void section(MainActivity a, LinearLayout content, String en, String ru) {
        TextView heading = new TextView(a);
        heading.setText(UiLanguage.text(a, en, ru));
        heading.setTextSize(14);
        heading.setTextColor(a.getColor(R.color.mbox_muted));
        heading.setPadding(0, a.dp(10), 0, a.dp(12));
        content.addView(heading);
    }

    private static void channelCard(MainActivity a, LinearLayout content, NotificationManager manager,
                                    String id, boolean enabled, boolean alert, String en, String ru, String detailEn, String detailRu) {
        NotificationChannel actual = manager.getNotificationChannel(id);
        a.addPageAction(content, UiLanguage.text(a, en, ru),
                status(a, actual, enabled, alert) + "\n" + UiLanguage.text(a, detailEn, detailRu), () -> openSettings(a, id));
    }

    static void addGuideAction(MainActivity a, LinearLayout card) {
        Button check = a.guideActionButton(UiLanguage.text(a, "Check notifications", "Проверить уведомления"), false);
        MainActivity.animatePress(check);
        check.setOnClickListener(v -> show(a));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.topMargin = a.dp(12);
        card.addView(check, params);
    }

    private static void openSettings(Activity a, String channel) {
        MBoxEventLog.event(a, "USER_NOTIFICATION_SETTINGS");
        if (channel != null) {
            try {
                a.startActivity(new Intent(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
                        .putExtra(Settings.EXTRA_APP_PACKAGE, a.getPackageName())
                        .putExtra(Settings.EXTRA_CHANNEL_ID, channel));
                return;
            } catch (RuntimeException ignored) { /* OEM fallback below. */ }
        }
        try {
            a.startActivity(new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                    .putExtra(Settings.EXTRA_APP_PACKAGE, a.getPackageName()));
        } catch (RuntimeException ignored) {
            try { a.startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + a.getPackageName()))); }
            catch (RuntimeException failure) { unavailable(a); }
        }
    }

    private static void unavailable(Activity a) {
        new AlertDialog.Builder(a, R.style.MBoxDialog)
                .setTitle(UiLanguage.text(a, "Notification settings unavailable", "Настройки уведомлений недоступны"))
                .setMessage(UiLanguage.text(a, "Open MBox notifications in Android system settings.", "Откройте настройки уведомлений MBox в системных настройках Android."))
                .setPositiveButton(UiLanguage.text(a, "Close", "Закрыть"), null).show();
    }

    private static String helpText(Context c) {
        return UiLanguage.text(c,
                "A notification in the shade is not proof of a banner. In the system channel settings allow notifications, choose High priority or Alerting and enable floating notifications if available. Depending on your Android version, this setting may be called Allow floating notifications, Pop on screen or Show as pop-up. Do Not Disturb and device settings can suppress banners. MBox cannot read every manufacturer's floating-notification setting.",
                "Запись в шторке не означает появление баннера. В системных настройках канала разрешите уведомления, выберите высокий приоритет или режим со звуком и включите всплывающие уведомления, если такой пункт есть. Название этой настройки зависит от версии Android и прошивки устройства. Режим «Не беспокоить» и настройки телефона могут скрывать баннеры. MBox не может прочитать все настройки всплывающих уведомлений производителя.");
    }

    private static void help(MainActivity a) {
        LinearLayout content = a.openPage(UiLanguage.text(a, "Floating notifications", "Всплывающие уведомления"),
                UiLanguage.text(a, "A notification in the shade is not proof of a banner.", "Уведомление в шторке не означает появление баннера."), MainActivity.Page.NOTIFICATION_HELP);
        section(a, content, "1. Allow notifications", "1. Разрешите уведомления");
        a.addPageAction(content, UiLanguage.text(a, "App notifications", "Уведомления приложения"),
                UiLanguage.text(a, "Allow MBox to send notifications in Android settings.", "Разрешите MBox отправлять уведомления в настройках Android."), () -> openSettings(a, null));
        section(a, content, "2. Configure the channels", "2. Настройте категории");
        for (String id : new String[]{STABILITY, RECOVERY}) {
            a.addPageAction(content, label(a, id), UiLanguage.text(a,
                    "Choose Alerting or High priority. Enable floating notifications if available. Sound and vibration are optional.",
                    "Выберите режим со звуком или высокий приоритет. Включите всплывающие уведомления, если такой пункт есть. Звук и вибрация — по желанию."), () -> openSettings(a, id));
        }
        section(a, content, "3. Additional system settings", "3. Дополнительные настройки системы");
        TextView note = new TextView(a);
        note.setText(helpText(a));
        note.setTextSize(14);
        note.setTextColor(a.getColor(R.color.mbox_muted));
        note.setLineSpacing(a.dp(4), 1f);
        note.setPadding(0, 0, 0, a.dp(18));
        content.addView(note);
        a.addPageAction(content, UiLanguage.text(a, "Open Android notification settings", "Открыть настройки уведомлений Android"),
                UiLanguage.text(a, "Check floating notifications and Do Not Disturb.", "Проверьте всплывающие уведомления и режим «Не беспокоить»."), () -> openSettings(a, null));
    }

    // A real local notification on the same channel, with its own tag. Tests
    // never replace a genuine recommendation or change its cooldown.
    static boolean postTest(Context c, String channel) {
        if (!STABILITY.equals(channel) && !RECOVERY.equals(channel)) return false;
        try {
            NotificationManager manager = c.getSystemService(NotificationManager.class);
            if (manager == null || !manager.areNotificationsEnabled()) return false;
            manager.createNotificationChannel(alertChannel(c, manager, channel));
            NotificationChannel actual = manager.getNotificationChannel(channel);
            if (actual == null || actual.getImportance() == NotificationManager.IMPORTANCE_NONE) return false;
            String message = UiLanguage.text(c, "This is a banner test, not a connection failure.", "Это проверка баннера, а не сбой соединения.");
            manager.cancel(TEST_TAG, TEST_ID);
            manager.notify(TEST_TAG, TEST_ID, new Notification.Builder(c, channel)
                    .setSmallIcon(R.drawable.ic_mbox_tile)
                    .setContentTitle(UiLanguage.text(c, "MBox: notification test", "MBox: проверка уведомлений"))
                    .setContentText(message).setStyle(new Notification.BigTextStyle().bigText(message))
                    .setVisibility(Notification.VISIBILITY_PRIVATE).setPriority(Notification.PRIORITY_HIGH)
                    .setAutoCancel(true).setTimeoutAfter(30_000L).build());
            MBoxEventLog.event(c, "NOTIFICATION_TEST_POSTED_" + (STABILITY.equals(channel) ? "STABILITY" : "RECOVERY"));
            return true;
        } catch (RuntimeException ignored) { return false; }
    }

    private static void cancelTest(Context c) {
        try {
            NotificationManager manager = c.getSystemService(NotificationManager.class);
            if (manager != null) manager.cancel(TEST_TAG, TEST_ID);
        } catch (RuntimeException ignored) { /* Test notification expires anyway. */ }
    }

    private static void testBanner(Activity a, String channel) {
        if (!postTest(a, channel)) {
            new AlertDialog.Builder(a, R.style.MBoxDialog)
                    .setTitle(UiLanguage.text(a, "Notification could not be posted", "Не удалось отправить уведомление"))
                    .setMessage(UiLanguage.text(a, "Check the app permission and channel settings, then try again.", "Проверьте разрешение приложения и настройки канала, затем повторите тест."))
                    .setPositiveButton(UiLanguage.text(a, "Settings", "Настройки"), (d, w) -> openSettings(a, channel))
                    .setNegativeButton(UiLanguage.text(a, "Close", "Закрыть"), null).show();
            return;
        }
        // Let Android/OEM UI display the heads-up banner before opening confirmation.
        a.getWindow().getDecorView().postDelayed(() -> {
            if (a.isFinishing() || a.isDestroyed()) {
                cancelTest(a);
                return;
            }
            new AlertDialog.Builder(a, R.style.MBoxDialog)
                    .setTitle(UiLanguage.text(a, "Did you see a banner?", "Появился баннер поверх экрана?"))
                    .setMessage(UiLanguage.text(a, "Check the top of the screen, not just the notification shade. If no banner appears, open the system channel settings and enable floating notifications.", "Проверьте верх экрана, а не только шторку. Если баннер не появился, откройте настройки канала и разрешите всплывающие уведомления."))
                    .setPositiveButton(UiLanguage.text(a, "Yes", "Да"), (d, w) -> {
                        cancelTest(a);
                        MBoxEventLog.event(a, "NOTIFICATION_BANNER_USER_CONFIRMED");
                    })
                    .setNegativeButton(UiLanguage.text(a, "No, settings", "Нет, настроить"), (d, w) -> {
                        cancelTest(a);
                        MBoxEventLog.event(a, "NOTIFICATION_BANNER_USER_NOT_SEEN");
                        openSettings(a, channel);
                    })
                    .setOnCancelListener(d -> cancelTest(a)).show();
        }, 6_000L);
    }
}
