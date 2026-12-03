package io.mbox.android;

import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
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
        String channelStatus = channel == null ? "missing (VPN service not started)" :
                channel.getImportance() == android.app.NotificationManager.IMPORTANCE_NONE
                ? "blocked by channel settings" :
                channel.getImportance() <= android.app.NotificationManager.IMPORTANCE_LOW
                ? "silent (importance " + channel.getImportance() + ")" :
                "enabled (importance " + channel.getImportance() + ")";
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
        return "State: " + MBoxVpnService.getState()
                + "\nProtocol: " + MBoxVpnService.getActiveProtocol()
                + "\nTransport: " + MBoxVpnService.getActiveTransport()
                + "\nPhase: " + MBoxVpnService.getConnectionPhase()
                + "\nConnection attempts: " + MBoxVpnService.getConnectionAttempts()
                + "\nRecovery attempts: " + MBoxVpnService.getRecoveryAttempts()
                + "\nConnected for: " + MBoxVpnService.getConnectedForSeconds() + " s"
                + "\nNotifications allowed: " + notificationsAllowed
                + "\nNotification channel: " + channelStatus
                + "\nNotification posted by app: " + posted
                + "\nLast error: " + MBoxVpnService.getLastError()
                + "\nQUIC DATAGRAM: " + MBoxVpnService.getDatagramState()
                + "\nEvent journal: " + MBoxEventLog.status()
                + "\n" + MBoxVpnService.getCoreDiagnostics()
                + "\n\nRead-only statistics since application process start.";
    }

    void show() {
        LinearLayout content = a.openPage("Diagnostics", "Connection status and advanced settings.",
                MainActivity.Page.DIAGNOSTICS);
        UpdatePanel.addBetaToggle(a, content);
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
        a.addPageAction(content, "Export event logs", "Save a private, bounded event journal", this::exportEventLogs);
        a.addPageAction(content,
                UiLanguage.text(a, "Recovery grace", "Время ожидания восстановления"),
                MBoxVpnService.recoveryGraceMinutes(a) + " min",
                this::showRecoveryGraceDialog);
        a.addPageAction(content, "Clear event logs", "Delete a app's journal", this::confirmClearEventLogs);
        lastDiagnosticsRedraw = android.os.SystemClock.elapsedRealtime();
    }

    private void showRecoveryGraceDialog() {
        final int[] values = {1, 5, 15, 30};
        final String[] options = {"1 min", "5 min", "15 min", "30 min"};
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

    private void exportEventLogs() {
        Intent document = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        document.addCategory(Intent.CATEGORY_OPENABLE);
        document.setType("text/plain");
        document.putExtra(Intent.EXTRA_TITLE, "MBox-events-" +
                java.time.LocalDate.now(java.time.ZoneOffset.UTC) + ".log");
        try { a.startActivityForResult(document, MainActivity.LAB_LOG_EXPORT_REQUEST); }
        catch (android.content.ActivityNotFoundException error) {
            a.uiMessage = "Document picker unavailable";
            a.refreshUi();
        }
    }

}
