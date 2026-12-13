package io.mbox.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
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
    private boolean testComplete;
    UpdatePanel(Activity a) {
        super(a); activity = a;
        setOrientation(VERTICAL);
        int pad = (int)(24 * a.getResources().getDisplayMetrics().density);
        setPadding(pad, pad / 2, pad, pad / 2);
        label = new TextView(a); label.setTextColor(a.getColor(R.color.mbox_text)); label.setTextSize(15);
        detail = new TextView(a); detail.setTextColor(a.getColor(R.color.mbox_muted)); detail.setTextSize(13);
        progress = new ProgressBar(a, null, android.R.attr.progressBarStyleHorizontal); progress.setMax(100);
        action = new Button(a, null, 0, R.style.MBoxDialogPrimaryButton);
        action.setBackgroundResource(R.drawable.mbox_dialog_primary);
        action.setTextColor(a.getColor(R.color.mbox_on_primary_bg));
        action.setAllCaps(false);
        addView(label); addView(detail); addView(progress);
        LinearLayout.LayoutParams actionParams = new LinearLayout.LayoutParams(-1, -2);
        actionParams.topMargin = pad / 2;
        addView(action, actionParams);
        refresh();
    }
    private String tr(String en, String ru) { return UiLanguage.text(activity, en, ru); }
    void refresh() {
        ReleaseUpdates.Offer offer = ReleaseUpdates.available(activity);
        UpdateDownload.Snapshot s = UpdateDownload.snapshot();
        boolean downloading = UpdateDownload.busy();
        if (offer == null && !downloading) { setVisibility(GONE); return; }
        setVisibility(VISIBLE);
        label.setText(tr("Version ", "Версия ") + (downloading ? s.tag : offer.tag));
        boolean same = offer != null && offer.tag.equals(s.tag);
        boolean ready = same && "ready".equals(s.state) && UpdateDownload.file(activity).isFile();
        progress.setVisibility(downloading || ready ? VISIBLE : GONE);
        if (downloading || ready) {
            int pct = s.total > 0 ? (int)(s.received * 100 / s.total) : 0;
            progress.setProgress(pct);
            detail.setText(String.format(Locale.getDefault(), "%.1f / %.1f MiB · %d%%",
                    s.received / 1048576.0, s.total / 1048576.0, pct));
        } else if (MBoxVpnService.updateLockdownEnabled()) {
            detail.setText(tr("Direct updates are unavailable while Android Lockdown is enabled.",
                    "Прямая загрузка недоступна при включённом Lockdown Android."));
        } else if (same && "no_network".equals(s.state)) {
            detail.setText(tr("No direct Internet route. Check Wi-Fi, mobile data and Android VPN settings.",
                    "Нет прямого доступа к интернету. Проверьте Wi-Fi, мобильную сеть и настройки VPN."));
        } else if (same && "error".equals(s.state)) {
            detail.setText(tr("Direct download or APK verification failed. Check network and Android VPN settings, then retry.",
                    "Ошибка прямой загрузки или проверки APK. Проверьте сеть и настройки VPN, затем повторите попытку."));
        } else detail.setText(offer.downloadable()
                ? tr("Download directly from GitHub, without MBox VPN", "Загрузка напрямую с GitHub, без MBox VPN")
                : tr("APK or SHA-256 missing in this release", "APK или SHA-256 отсутствует в этом релизе"));
        action.setEnabled(true);
        action.setVisibility(VISIBLE);
        testComplete = UpdateTest.ENABLED && same && UpdateTest.isOffer(offer)
                && !downloading && "test_downgrade".equals(s.state);
        if (UpdateTest.ENABLED && testComplete) {
            progress.setVisibility(VISIBLE);
            progress.setProgress(100);
            detail.setText(tr("Test passed: APK verified. An older or equal version cannot be installed as an update.",
                    "Тест пройден: APK проверен. Установка старой или равной версии как обновления запрещена."));
            action.setVisibility(GONE);
            action.setOnClickListener(null);
        } else if (downloading) {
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
            // No CONNECTED gate; the worker validates the physical network and Lockdown.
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
        private boolean testFinished;

        DialogController(Activity activity) { this.activity = activity; }
        void start() { started = true; shownTag = ""; testFinished = false; }
        void stop() { started = false; if (dialog != null) dialog.dismiss(); }

        void refresh() {
            if (!started || testFinished || activity.isFinishing() || activity.isDestroyed()) return;
            ReleaseUpdates.Offer offer = ReleaseUpdates.available(activity);
            boolean busy = UpdateDownload.busy();
            String tag = busy ? UpdateDownload.snapshot().tag : offer == null ? "" : offer.tag;
            if (dialog != null && dialog.isShowing()) {
                if (tag.isEmpty()) dialog.dismiss();
                else {
                    shownTag = tag;
                    panel.refresh();
                    if (UpdateTest.ENABLED && panel.testComplete)
                        dialog.getButton(AlertDialog.BUTTON_NEGATIVE).setText(
                                UiLanguage.text(activity, "Close", "Закрыть"));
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
            final boolean diagnostic = UpdateTest.ENABLED && UpdateTest.isOffer(offer);
            next.setOnDismissListener(ignored -> {
                if (dialog == next) { dialog = null; panel = null; }
                if (UpdateTest.ENABLED && started && diagnostic) {
                    if (UpdateDownload.busy()) UpdateDownload.cancel();
                    UpdateTest.endTest(offer);
                    testFinished = true;
                }
            });
            dialog = next;
            shownTag = tag;
            next.show();
            if (UpdateTest.ENABLED && panel.testComplete)
                next.getButton(AlertDialog.BUTTON_NEGATIVE).setText(UiLanguage.text(activity, "Close", "Закрыть"));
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
        float density = a.getResources().getDisplayMetrics().density;
        int pad = Math.round(18 * density);
        LinearLayout card = new LinearLayout(a);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(pad, pad, pad, pad);
        android.graphics.drawable.GradientDrawable bg = new android.graphics.drawable.GradientDrawable();
        bg.setColor(a.getColor(R.color.mbox_surface));
        bg.setCornerRadius(Math.round(17 * density));
        bg.setStroke(Math.max(1, Math.round(density)), a.getColor(R.color.mbox_border));
        card.setBackground(bg);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.bottomMargin = Math.round(12 * density);
        content.addView(card, lp);
        TextView heading = new TextView(a);
        heading.setText(UiLanguage.text(a, "Participation in testing", "Участие в тестировании"));
        heading.setTextSize(16);
        heading.setTextColor(a.getColor(R.color.mbox_text));
        heading.setTypeface(null, android.graphics.Typeface.BOLD);
        card.addView(heading);
        Switch toggle = new Switch(a);
        toggle.setText(UiLanguage.text(a, "Include prereleases", "Получать предварительные версии"));
        toggle.setTextColor(a.getColor(R.color.mbox_text));
        toggle.setPadding(0,Math.round(6*density),0,Math.round(6*density));
        toggle.setChecked(ReleaseUpdates.beta(a));
        toggle.setOnCheckedChangeListener((button, checked) -> ReleaseUpdates.setBeta(a, checked));
        card.addView(toggle);
        TextView warning = new TextView(a);
        warning.setText(UiLanguage.text(a,
                "Alpha, Beta and RC may contain bugs. Off prefers stable releases; prereleases are offered if no stable release exists.",
                "Alpha, Beta и RC могут содержать ошибки. Выкл. — предпочтение стабильных версий; если их нет, предлагаются предварительные."));
        warning.setTextSize(13);
        warning.setTextColor(a.getColor(R.color.mbox_muted));
        card.addView(warning);
    }
}
