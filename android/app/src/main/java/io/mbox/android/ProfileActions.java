package io.mbox.android;

import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.TextUtils;
import android.text.SpannableString;
import android.text.style.RelativeSizeSpan;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.ImageButton;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Stable profile actions and two-line connection status. */
final class ProfileActions {
    static int errorColor(MainActivity a) {
        return (a.getResources().getConfiguration().uiMode & android.content.res.Configuration.UI_MODE_NIGHT_MASK)
                == android.content.res.Configuration.UI_MODE_NIGHT_YES ? 0xffffaaaa : a.getColor(R.color.mbox_danger);
    }

    private static void fixedText(TextView field, int count) {
        field.setLines(count);
        field.setEllipsize(TextUtils.TruncateAt.END);
        field.setGravity(Gravity.CENTER);
        android.graphics.Paint.FontMetricsInt f = field.getPaint().getFontMetricsInt();
        int height = field.getPaddingTop() + field.getPaddingBottom() + f.bottom - f.top
                + (count - 1) * field.getLineHeight();
        field.setLayoutParams(new LinearLayout.LayoutParams(-1, height));
    }

    static TextView addHeading(MainActivity a, LinearLayout panel, TextView profile, TextView summary) {
        TextView provider = new TextView(a);
        provider.setTypeface(null, Typeface.BOLD);
        provider.setTextSize(25);
        provider.setTextColor(a.getColor(R.color.mbox_text));
        provider.setOnClickListener(v -> profile.performClick());
        fixedText(provider, 1);
        fixedText(profile, 1);
        fixedText(summary, 2);
        LinearLayout names = new LinearLayout(a);
        names.setOrientation(LinearLayout.VERTICAL);
        names.setGravity(Gravity.CENTER_VERTICAL);
        names.addView(provider);
        names.addView(profile);
        panel.addView(names, new LinearLayout.LayoutParams(-1,
                provider.getLayoutParams().height + profile.getLayoutParams().height));
        panel.addView(summary);
        summary.setOnClickListener(v -> new android.app.AlertDialog.Builder(a, R.style.MBoxDialog)
                .setTitle(a.ui("Profiles")).setMessage(summary.getText())
                .setPositiveButton(android.R.string.ok, null).show());
        return provider;
    }

    static void bindHeading(TextView provider, TextView profile, CharSequence heading) {
        if (provider == null) { profile.setText(heading); return; }
        String label = heading.toString();
        int split = label.indexOf('\n');
        provider.setVisibility(split < 0 ? View.GONE : View.VISIBLE);
        provider.setText(split < 0 ? "" : label.substring(0, split));
        profile.setText(label.substring(split + 1));
    }

    private static void fitButton(Button button, int size) {
        button.setMaxLines(1);
        button.setEllipsize(TextUtils.TruncateAt.END);
        button.setAutoSizeTextTypeUniformWithConfiguration(12, size, 1, android.util.TypedValue.COMPLEX_UNIT_SP);
    }

    static void addButtons(MainActivity a, LinearLayout root, Button start, Button stop) {
        LinearLayout actions = new LinearLayout(a);
        actions.setOrientation(LinearLayout.HORIZONTAL);
        for (Button b : new Button[]{start, stop}) {
            fitButton(b, 17);
            b.setPadding(a.dp(6), 0, a.dp(6), 0);
            actions.addView(b, new LinearLayout.LayoutParams(0, a.dp(60), 1f));
        }
        root.addView(actions, new LinearLayout.LayoutParams(-1, a.dp(60)));
    }

    static boolean canReconnect(MBoxVpnService.State state) {
        return state == MBoxVpnService.State.CONNECTED || state == MBoxVpnService.State.RECOVERING
                || (state == MBoxVpnService.State.FAILED && MBoxVpnService.retryPaused());
    }

    static void configureStatus(MainActivity a, TextView status) {
        fixedText(status, 2);
        status.setAutoSizeTextTypeUniformWithConfiguration(13, 19, 1, android.util.TypedValue.COMPLEX_UNIT_SP);
        status.setOnClickListener(v -> ConnectionDetails.show(a, status));
    }

    static boolean inProgress(MBoxVpnService.State state) {
        return state == MBoxVpnService.State.CONNECTING || state == MBoxVpnService.State.VERIFYING
                || state == MBoxVpnService.State.RECOVERING;
    }

    static void prepareStatus(TextView status, MBoxVpnService.State state) {
        if (!inProgress(state)) status.setTag(null);
        status.setClickable(true);
    }

    static void failed(MainActivity a, TextView status, String error) {
        if (error.isEmpty()) error = UiLanguage.text(a, "Connection failed", "Ошибка подключения");
        status.setTag(QuotaRetry.details(a, error, MBoxVpnService.getState() == MBoxVpnService.State.STOPPED));
        String title = UiLanguage.text(a, "Connection failed", "Сбой подключения");
        if (SubscriptionStore.quotaBlocked(a)) title = UiLanguage.text(a, "Traffic used up", "Трафик исчерпан");
        else if (error.equals(QuotaRetry.accountMessage(a))) title = UiLanguage.text(a, "Access restricted", "Доступ ограничен");
        else if (error.equals(QuotaRetry.checkMessage(a))) title = UiLanguage.text(a, "Retries paused", "Повторы остановлены");
        lines(status, title, UiLanguage.text(a, "Details  ›", "Подробнее  ›"));
    }

    static void progress(MainActivity a, TextView status, MBoxVpnService.State state, String phase, String cause) {
        String title;
        String detail = ConnectionSteps.latest(UiLanguage.russian(a), phase);
        if (state == MBoxVpnService.State.CONNECTING) {
            title = UiLanguage.text(a, "Connecting…", "Подключение…");
        } else if (state == MBoxVpnService.State.VERIFYING) {
            title = UiLanguage.text(a, "Verifying connection…", "Проверка соединения…");
        } else {
            title = UiLanguage.text(a, "Reconnecting…", "Восстановление…");
            long seconds = MBoxVpnService.retrySeconds();
            if (seconds > 0) detail = UiLanguage.text(a, "Retry in " + seconds + " s", "Повтор через " + seconds + " с");
        }
        status.setTag((title + "\n" + phase + "\n" + cause).trim());
        lines(status, title, detail);
    }

    private static void lines(TextView status, String title, String detail) {
        String label = title + "\n" + detail;
        if (label.contentEquals(status.getText())) return;
        SpannableString lines = new SpannableString(label);
        int start = title.length() + 1;
        if (start < lines.length()) {
            lines.setSpan(new RelativeSizeSpan(0.75f), start, lines.length(), android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        }
        status.setText(lines);
    }

    static void add(MainActivity a, LinearLayout panel, Button chooseLocation, ImageButton reconnectButton) {
        for (View action : new View[]{chooseLocation, reconnectButton}) {
            GradientDrawable background = new GradientDrawable();
            background.setColor(a.getColor(R.color.mbox_surface_alt));
            background.setCornerRadius(a.dp(16));
            background.setStroke(a.dp(1), a.getColor(R.color.mbox_border));
            action.setBackground(background);
            action.setBackgroundTintList(null);
        }
        chooseLocation.setTextColor(a.getColor(R.color.mbox_text));
        chooseLocation.setTextSize(15);
        fitButton(chooseLocation, 15);
        chooseLocation.setPadding(a.dp(8), a.dp(6), a.dp(8), a.dp(6));

        reconnectButton.setImageResource(R.drawable.ic_mbox_reconnect);
        reconnectButton.setContentDescription(UiLanguage.text(a, "Reconnect", "Переподключиться"));
        reconnectButton.setTooltipText(reconnectButton.getContentDescription());
        reconnectButton.setPadding(0, 0, 0, 0);
        LinearLayout profileActions = new LinearLayout(a);
        profileActions.setOrientation(LinearLayout.HORIZONTAL);
        profileActions.setGravity(Gravity.CENTER_VERTICAL);
        profileActions.addView(chooseLocation, new LinearLayout.LayoutParams(0, a.dp(48), 1f));
        LinearLayout.LayoutParams reconnectLayout = new LinearLayout.LayoutParams(a.dp(48), a.dp(48));
        reconnectLayout.setMarginStart(a.dp(12));
        profileActions.addView(reconnectButton, reconnectLayout);
        LinearLayout.LayoutParams profileRow = new LinearLayout.LayoutParams(-1, -2);
        profileRow.topMargin = a.dp(12);
        panel.addView(profileActions, profileRow);
    }
}
