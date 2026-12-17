package io.mbox.android;

final class SupportDetails {
    private SupportDetails() {}

    static String extra(android.content.Context c) {
        android.app.NotificationManager nm = c.getSystemService(android.app.NotificationManager.class);
        android.app.NotificationChannel channel = nm.getNotificationChannel(MBoxVpnService.getNotificationChannelId());
        boolean posted = false;
        for (android.service.notification.StatusBarNotification item : nm.getActiveNotifications())
            if (item.getId() == MBoxVpnService.getNotificationId()) posted = true;
        return "\nChannel importance=" + (channel == null ? "unknown" : channel.getImportance())
                + "\nNotifications allowed=" + nm.areNotificationsEnabled() + "\nVPN notification posted=" + posted
                + "\nLast probe RTT=" + MBoxVpnService.pathRtt();
    }
}
