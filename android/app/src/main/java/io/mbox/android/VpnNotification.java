package io.mbox.android;

import android.app.Notification;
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
                .addAction(android.R.drawable.ic_popup_sync,
                        UiLanguage.text(context, "Reconnect", "Переподключиться"), reconnect)
                .addAction(android.R.drawable.ic_media_pause,
                        UiLanguage.text(context, "Disconnect"), stop)
                .setSmallIcon(R.drawable.ic_mbox_tile);
        if (android.os.Build.VERSION.SDK_INT >= 31) {
            builder.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        }
        return builder.build();
    }
    private VpnNotification() {}
}
