package io.mbox.android;

import android.app.AlertDialog;
import android.content.Context;
import android.graphics.drawable.GradientDrawable;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Existing hidden screen, excluded from normal release compilation. */
final class DiagnosticsPage {
    static final boolean ENABLED = true;
    private final MainActivity a;
    private TextView diagnosticsView;
    private long lastDiagnosticsRedraw;
    DiagnosticsPage(MainActivity a) { this.a = a; }
    void clear() { diagnosticsView = null; }
    void refresh() {
        if (diagnosticsView == null) return;
        long now = android.os.SystemClock.elapsedRealtime();
        if (now - lastDiagnosticsRedraw >= 2000) {
            lastDiagnosticsRedraw = now;
            diagnosticsView.setText(diagnosticsSnapshot());
        }
    }
    private String diagnosticsSnapshot() {
        android.app.NotificationManager manager = (android.app.NotificationManager)
                a.getSystemService(Context.NOTIFICATION_SERVICE);
        boolean notificationsAllowed = manager != null && manager.areNotificationsEnabled();
        android.app.NotificationChannel channel = manager == null ? null
                : manager.getNotificationChannel(MBoxVpnService.getNotificationChannelId());
        String channelStatus = channel == null ? a.ui("missing (VPN service not started)") :
                channel.getImportance() == android.app.NotificationManager.IMPORTANCE_NONE
                ? a.ui("blocked by channel settings") :
                channel.getImportance() <= android.app.NotificationManager.IMPORTANCE_LOW
                ? a.ui("silent (importance ") + channel.getImportance() + ")" :
                a.ui("enabled (importance ") + channel.getImportance() + ")";
        boolean posted = false;
        if (manager != null) {
            for (android.service.notification.StatusBarNotification notification :
                    manager.getActiveNotifications()) {
                if (notification.getId() == MBoxVpnService.getNotificationId()) {
                    posted = true;
                    break;
                }
            }
        }
        return a.ui("State: ") + a.ui(MBoxVpnService.getState().name())
                + "\n" + a.ui("Maintenance: ") + StabilitySettings.description(a)
                + "\n" + a.ui("Preflight RTT (last test): ") + MBoxVpnService.pathRtt()
                + "\n" + a.ui("Protocol: ") + MBoxVpnService.getActiveProtocol()
                + "\n" + a.ui("Transport: ") + MBoxVpnService.getActiveTransport()
                + "\n" + a.ui("Phase: ") + UiLanguage.message(a, MBoxVpnService.getConnectionPhase())
                + "\n" + a.ui("Connection attempts: ") + MBoxVpnService.getConnectionAttempts()
                + "\n" + a.ui("Recovery attempts: ") + MBoxVpnService.getRecoveryAttempts()
                + "\n" + a.ui("Connected for: ") + MBoxVpnService.getConnectedForSeconds() + UiLanguage.text(a, " s", " с")
                + "\n" + a.ui("Notifications allowed: ") + a.ui(Boolean.toString(notificationsAllowed))
                + "\n" + a.ui("Notification channel: ") + channelStatus
                + "\n" + a.ui("Notification posted by app: ") + a.ui(Boolean.toString(posted))
                + "\n" + a.ui("Last error: ") + UiLanguage.message(a, MBoxVpnService.getLastError())
                + "\n" + a.ui("QUIC DATAGRAM: ") + a.ui(MBoxVpnService.getDatagramState())
                + "\n" + a.ui("Event journal: ") + a.ui(MBoxEventLog.status())
                + "\n" + UiLanguage.coreStatistics(a, MBoxVpnService.getCoreDiagnostics())
                + "\n\n" + UiLanguage.text(a, "Read-only statistics since application process start.",
                        "Статистика с запуска процесса приложения (только чтение).");
    }

    void show() {
        LinearLayout content = a.openPage("Diagnostics", "Connection status and advanced settings.",
                MainActivity.Page.DIAGNOSTICS);
        if (ReleaseUpdates.production(a)) {
            a.addPageAction(content,
                    UiLanguage.text(a, "Test app update", "Тест обновления приложения"),
                    UiLanguage.text(a, "Choose a release for the next launch only", "Выбрать релиз только для следующего запуска"),
                    () -> UpdateTest.choose(a));
        }
        diagnosticsView = new TextView(a);
        diagnosticsView.setTextSize(14);
        diagnosticsView.setTextColor(a.getColor(R.color.mbox_text));
        diagnosticsView.setTextIsSelectable(true);
        diagnosticsView.setLineSpacing(a.dp(5), 1f);
        diagnosticsView.setPadding(a.dp(22), a.dp(26), a.dp(22), a.dp(26));
        GradientDrawable background = new GradientDrawable();
        background.setColor(a.getColor(R.color.mbox_surface));
        background.setCornerRadius(a.dp(18));
        background.setStroke(a.dp(1), a.getColor(R.color.mbox_border));
        diagnosticsView.setBackground(background);
        diagnosticsView.setText(diagnosticsSnapshot());
        LinearLayout.LayoutParams diagnosticsParams = new LinearLayout.LayoutParams(-1, -2);
        diagnosticsParams.bottomMargin = a.dp(18);
        content.addView(diagnosticsView, diagnosticsParams);
        a.addPageAction(content, "Transport settings", "Available while VPN is stopped", () -> TransportSettings.show(a));
        a.addPageAction(content, "UDP routing (developer)", "AUTO / STREAMS only / DATAGRAM only", () -> TransportSettings.showUdpMode(a));
        a.addPageAction(content, "UDP Lab: STUN through VPN", "Check public UDP IP through active MBox VPN", a::runUdpProbe);
        a.addPageAction(content, UiLanguage.text(a,"Measure QUIC / HTTPS","Проверить QUIC / HTTPS"),
                UiLanguage.text(a,
                        "Check the current connection. Results appear under Preflight RTT (last test) in the information panel above.",
                        "Проверить текущее подключение. Результаты появятся в строке «RTT проверки (последний тест)» в информационной панели выше."), () -> {
                    if (!MBoxVpnService.requestPathProbe()) android.widget.Toast.makeText(a,
                            UiLanguage.text(a,"Connect first","Сначала подключитесь"),android.widget.Toast.LENGTH_SHORT).show();
                });
        a.addPageAction(content, UiLanguage.text(a,"Test stability notification","Тест уведомления о нестабильности"),
                UiLanguage.text(a,"Post a local test notification","Показать локальное тестовое уведомление"), () -> StabilitySettings.notifyOffer(a,true));
        a.addPageAction(content, "Export event logs", "Save a local event journal for support", a::exportEventLogs);
        a.addPageAction(content,
                UiLanguage.text(a, "Recovery grace", "Время ожидания восстановления"),
                MBoxVpnService.recoveryGraceMinutes(a) + UiLanguage.text(a, " min", " мин"),
                this::showRecoveryGraceDialog);
        a.addPageAction(content, "Clear event logs", "Delete a app's journal", this::confirmClearEventLogs);
        lastDiagnosticsRedraw = android.os.SystemClock.elapsedRealtime();
    }

    private void showRecoveryGraceDialog() {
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
                    dialog.dismiss();
                    show();
                })
                .setNegativeButton(a.ui("Cancel"), null)
                .show();
    }

    private void confirmClearEventLogs() {
        new AlertDialog.Builder(a, R.style.MBoxDialog)
                .setTitle(a.ui("Clear event logs"))
                .setMessage(a.ui("Delete locally stored event logs?"))
                .setNegativeButton(a.ui("Cancel"), null)
                .setPositiveButton(a.ui("Clear"), (d, w) ->
                        MBoxEventLog.clear(a, a.handler, () -> {
                            a.uiMessage = "Event logs cleared";
                            show();
                        })).show();
    }

}
