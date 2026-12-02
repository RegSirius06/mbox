package io.mbox.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;
import java.util.Locale;

/** Modal update content; reuses the visible Activity refresh, without a new timer. */
final class UpdatePanel extends LinearLayout {
    private final Activity activity;
    private final TextView label, detail;
    private final ProgressBar progress;
    private final Button action;
    UpdatePanel(Activity a) {
        super(a); activity = a;
        setOrientation(VERTICAL);
        int pad = (int)(12 * a.getResources().getDisplayMetrics().density);
        setPadding(pad, pad, pad, pad);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(a.getColor(R.color.mbox_surface)); bg.setCornerRadius(pad);
        bg.setStroke(1, a.getColor(R.color.mbox_border)); setBackground(bg);
        label = new TextView(a); label.setTextColor(a.getColor(R.color.mbox_text)); label.setTextSize(15);
        detail = new TextView(a); detail.setTextColor(a.getColor(R.color.mbox_muted)); detail.setTextSize(13);
        progress = new ProgressBar(a, null, android.R.attr.progressBarStyleHorizontal); progress.setMax(100);
        action = new Button(a); action.setAllCaps(false);
        addView(label); addView(detail); addView(progress); addView(action);
        refresh();
    }
    private String tr(String en, String ru) { return UiLanguage.text(activity, en, ru); }
    void refresh() {
        ReleaseUpdates.Offer offer = ReleaseUpdates.available(activity);
        UpdateDownload.Snapshot s = UpdateDownload.snapshot();
        boolean downloading = UpdateDownload.busy();
        if (offer == null && !downloading) { setVisibility(GONE); return; }
        setVisibility(VISIBLE);
        label.setText(tr("MBox update · ", "Обновление MBox · ") + (downloading ? s.tag : offer.tag));
        boolean same = offer != null && offer.tag.equals(s.tag);
        boolean ready = same && "ready".equals(s.state) && UpdateDownload.file(activity).isFile();
        progress.setVisibility(downloading || ready ? VISIBLE : GONE);
        if (downloading || ready) {
            int pct = s.total > 0 ? (int)(s.received * 100 / s.total) : 0;
            progress.setProgress(pct);
            detail.setText(String.format(Locale.getDefault(), "%.1f / %.1f MiB · %d%%",
                    s.received / 1048576.0, s.total / 1048576.0, pct));
        } else if (same && "error".equals(s.state)) {
            detail.setText(tr("Download or APK verification failed. Try again.", "Ошибка загрузки или проверки APK. Повторите попытку."));
        } else detail.setText(offer.downloadable()
                ? tr("Download through MBox VPN", "Загрузка через MBox VPN")
                : tr("APK not available in this release", "APK отсутствует в этом релизе"));
        action.setEnabled(true);
        if (downloading) {
            action.setText(tr("Cancel download", "Отменить загрузку"));
            action.setOnClickListener(v -> UpdateDownload.cancel());
        } else if (ready) {
            action.setText(tr("Install update", "Установить обновление"));
            action.setOnClickListener(v -> perform(() -> UpdateDownload.install(activity, offer)));
        } else if (!offer.downloadable()) {
            action.setText(tr("Open GitHub releases", "Открыть релизы GitHub"));
            action.setOnClickListener(v -> perform(() -> activity.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(ReleaseUpdates.releasesUrl())))));
        } else {
            action.setText(tr("Download update", "Скачать обновление"));
            action.setEnabled(MBoxVpnService.getState() == MBoxVpnService.State.CONNECTED);
            action.setOnClickListener(v -> UpdateDownload.start(activity, offer));
        }
    }
    private void perform(Runnable action) {
        try { action.run(); } catch (RuntimeException error) {
            Toast.makeText(activity, tr("Unable to open installer or browser", "Не удалось открыть установщик или браузер"), Toast.LENGTH_LONG).show();
        }
    }
    /** One offer per foreground visit, not a persistent notification or a home-screen row. */
    static final class DialogController {
        private final Activity activity;
        private AlertDialog dialog;
        private UpdatePanel panel;
        private String shownTag = "";
        private boolean started;

        DialogController(Activity activity) { this.activity = activity; }
        void start() { started = true; shownTag = ""; }
        void stop() { started = false; if (dialog != null) dialog.dismiss(); }

        void refresh() {
            if (!started || activity.isFinishing() || activity.isDestroyed()) return;
            ReleaseUpdates.Offer offer = ReleaseUpdates.available(activity);
            boolean busy = UpdateDownload.busy();
            String tag = busy ? UpdateDownload.snapshot().tag : offer == null ? "" : offer.tag;
            if (dialog != null && dialog.isShowing()) {
                if (tag.isEmpty()) dialog.dismiss();
                else {
                    shownTag = tag;
                    panel.refresh();
                }
                return;
            }
            // Do not stack this over a profile confirmation, permission prompt or another dialog.
            if (tag.isEmpty() || tag.equals(shownTag) || !activity.hasWindowFocus()) return;
            panel = new UpdatePanel(activity);
            AlertDialog next = new AlertDialog.Builder(activity, R.style.MBoxDialog)
                    .setTitle(UiLanguage.text(activity, "App update", "Обновление приложения"))
                    .setView(panel)
                    .setNegativeButton(UiLanguage.text(activity, "Later", "Позже"), null)
                    .create();
            next.setOnDismissListener(ignored -> {
                if (dialog == next) { dialog = null; panel = null; }
            });
            dialog = next;
            shownTag = tag;
            next.show();
        }
    }

    /** Local APK identity, read on home construction; no update request or timer. */
    static void addVersionFooter(Activity a, LinearLayout content) {
        TextView footer = new TextView(a);
        footer.setTextSize(12);
        footer.setTextColor(a.getColor(R.color.mbox_muted));
        footer.setGravity(android.view.Gravity.CENTER);
        String version = null;
        try { version = ReleaseUpdates.current(a); } catch (Exception ignored) { }
        if (version == null || version.trim().isEmpty()) {
            footer.setText(UiLanguage.text(a, "Version unavailable", "Версия недоступна"));
        } else {
            String type = ReleaseVersion.displayType(version);
            if ("Stable".equals(type)) type = UiLanguage.text(a, "Stable", "Стабильная");
            else if ("Unknown".equals(type)) type = UiLanguage.text(a, "Unknown", "Неизвестно");
            footer.setText(version + " (" + type + ")");
        }
        content.addView(footer, new LinearLayout.LayoutParams(-1, -2));
    }

    static void addBetaToggle(Activity a, LinearLayout content) {
        if (!ReleaseUpdates.production(a)) return;
        Switch toggle = new Switch(a);
        toggle.setText(UiLanguage.text(a, "Include beta releases", "Получать бета-версии"));
        toggle.setChecked(ReleaseUpdates.beta(a));
        toggle.setOnCheckedChangeListener((button, checked) -> ReleaseUpdates.setBeta(a, checked));
        content.addView(toggle);
    }
}
