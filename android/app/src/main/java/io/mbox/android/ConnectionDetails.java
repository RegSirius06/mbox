package io.mbox.android;

import android.app.AlertDialog;
import android.graphics.Typeface;
import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/** Most recent step first. Keep the reader's position when reviewing older steps. */
final class ConnectionDetails {
    static void show(MainActivity a, TextView status) {
        boolean ru = UiLanguage.russian(a);
        ScrollView scroll = new ScrollView(a);
        LinearLayout body = new LinearLayout(a);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(a.dp(22), a.dp(10), a.dp(22), a.dp(10));
        scroll.addView(body);
        int text = a.getColor(R.color.mbox_text), muted = a.getColor(R.color.mbox_muted);
        int accent = a.getColor(R.color.mbox_accent);
        TextView summary = label(a, "", 16, text);
        summary.setLineSpacing(a.dp(2), 1);
        body.addView(summary);
        TextView caption = label(a, ru ? "Время от запуска VPN · новые сверху"
                : "Time since VPN start · newest first", 13, muted);
        caption.setPadding(0, a.dp(16), 0, a.dp(8));
        body.addView(caption);
        LinearLayout list = new LinearLayout(a);
        list.setOrientation(LinearLayout.VERTICAL);
        body.addView(list);
        AlertDialog dialog = new AlertDialog.Builder(a, R.style.MBoxDialog)
                .setTitle(ru ? "Подключение" : "Connection")
                .setView(scroll)
                .setPositiveButton(android.R.string.ok, null).create();
        Runnable update = new Runnable() {
            private ConnectionSteps latest;
            @Override public void run() {
                if (a.isDestroyed()) return;
                Object full = status.getTag();
                String current = (full == null ? status.getText() : full).toString();
                if (!current.contentEquals(summary.getText())) summary.setText(current);
                ConnectionSteps[] events = ConnectionSteps.history();
                ConnectionSteps last = events.length == 0 ? null : events[events.length - 1];
                caption.setVisibility(last == null ? View.GONE : View.VISIBLE);
                if (scroll.getScrollY() == 0 && latest != last) {
                    latest = last;
                    list.removeAllViews();
                    for (int i = events.length - 1; i >= 0; i--) {
                        ConnectionSteps e = events[i];
                        LinearLayout row = new LinearLayout(a);
                        row.setGravity(Gravity.CENTER_VERTICAL);
                        row.setPadding(0, a.dp(8), 0, a.dp(8));
                        boolean ok = e.result == ConnectionSteps.Result.OK;
                        boolean failed = e.result == ConnectionSteps.Result.ERROR;
                        TextView icon = label(a, ok ? "✓" : failed ? "!" : "•", 16,
                                ok ? accent : failed ? ProfileActions.errorColor(a) : muted);
                        icon.setTypeface(null, Typeface.BOLD);
                        icon.setContentDescription(ok ? (ru ? "Успешно" : "Success")
                                : failed ? (ru ? "Ошибка" : "Error") : null);
                        row.addView(icon, new LinearLayout.LayoutParams(a.dp(24), -2));
                        TextView title = label(a, e.label(ru), 14, text);
                        if (e == latest) title.setTypeface(null, Typeface.BOLD);
                        row.addView(title, new LinearLayout.LayoutParams(0, -2, 1f));
                        TextView time = label(a, e.time(ru), 12, muted);
                        time.setPadding(a.dp(8), 0, 0, 0);
                        time.setMaxWidth(a.dp(100));
                        time.setGravity(Gravity.END);
                        time.setFontFeatureSettings("tnum");
                        row.addView(time, new LinearLayout.LayoutParams(-2, -2));
                        list.addView(row);
                    }
                }
                a.handler.postDelayed(this, 500);
            }
        };
        dialog.setOnDismissListener(d -> a.handler.removeCallbacks(update));
        update.run();
        dialog.show();
    }

    private static TextView label(MainActivity a, String s, int sp, int color) {
        TextView view = new TextView(a);
        view.setText(s);
        view.setTextSize(sp);
        view.setTextColor(color);
        return view;
    }
    private ConnectionDetails() {}
}
