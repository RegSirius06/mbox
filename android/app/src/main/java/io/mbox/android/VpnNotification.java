package io.mbox.android;

import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;

/** One notification style for initial foreground and later state updates. */
final class VpnNotification {
    static Notification build(Context context, String channel, String text, PendingIntent open, PendingIntent stop, PendingIntent reconnect) {
        Notification.Builder builder = new Notification.Builder(context, channel)
                .setContentTitle("MBox · VPN")
                .setContentText(UiLanguage.message(context, text))
                .setContentIntent(open)
                .setCategory(Notification.CATEGORY_SERVICE)
                .setVisibility(Notification.VISIBILITY_PRIVATE)
                .setOnlyAlertOnce(true)
                .setBadgeIconType(Notification.BADGE_ICON_NONE)
                .setOngoing(true)
                .setSmallIcon(R.drawable.ic_mbox_tile);
        if (reconnect != null) builder.addAction(android.R.drawable.ic_popup_sync,
                UiLanguage.text(context, "Reconnect", "Переподключиться"), reconnect);
        builder.addAction(android.R.drawable.ic_media_pause, UiLanguage.text(context, "Disconnect"), stop);
        if (android.os.Build.VERSION.SDK_INT >= 31) {
            builder.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        }
        return builder.build();
    }
    static boolean displayed(Context context, int id, String text) {
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        if (manager == null || !manager.areNotificationsEnabled()) return true;
        try {
            for (android.service.notification.StatusBarNotification entry : manager.getActiveNotifications()) {
                if (entry.getId() == id && entry.getTag() == null
                        && android.text.TextUtils.equals(UiLanguage.message(context, text), entry.getNotification().extras.getCharSequence(Notification.EXTRA_TEXT))) {
                    MBoxEventLog.event(context, "VPN_NOTIFICATION_CONNECTED_CONFIRMED");
                    return true;
                }
            }
            MBoxEventLog.event(context, "VPN_NOTIFICATION_CONNECTED_RETRY");
            return false;
        } catch (RuntimeException unavailable) {
            // OEM notification inspection is diagnostic; never disturb the tunnel.
            return true;
        }
    }

    private VpnNotification() {}
}
