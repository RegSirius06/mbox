package io.mbox.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.ScrollView;
import android.widget.TextView;

/** Policy for the next connection. The core owns AUTO. */
final class TransportSettings {
    private static final String PREFS = "mbox-transport-settings";
    private static final String MODE = "mode-v2";

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static TransportPolicy.Mode mode(Context c) {
        String value = prefs(c).getString(MODE, null);
        if (value == null) return null;
        try { return TransportPolicy.Mode.valueOf(value); }
        catch (IllegalArgumentException invalid) { return TransportPolicy.Mode.AUTO; }
    }

    // Stable QUIC feature, enabled automatically whenever QUIC is configured.
    // HTTPS does not start a DATAGRAM lane.
    enum UdpMode { AUTO, STREAMS, DATAGRAMS }

    static UdpMode udpMode(Context c) {
        return UdpMode.AUTO;
    }

    // Capability and user selection are separate: datagrams() reports whether
    // this profile has a QUIC gateway; datagramsEnabled() applies the production policy.
    static boolean datagrams(Context c) { return QuicLabTransport.configured(c); }

    static boolean datagramsEnabled(Context c) {
        return datagrams(c) && udpMode(c) != UdpMode.STREAMS;
    }

    static String summary(Context c) {
        TransportPolicy.Mode policy = mode(c);
        if (policy == null) policy = TransportPolicy.Mode.AUTO;
        return policy.name() + (QuicLabTransport.configured(c) ? "" :
                tr(c, " · QUIC unavailable in this profile", " · В профиле нет QUIC"));
    }

    static void show(Activity a, Runnable saved) {
        SharedPreferences p = prefs(a);
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (20 * a.getResources().getDisplayMetrics().density);
        box.setPadding(pad, pad / 2, pad, pad / 2);
        ScrollView scroll = new ScrollView(a);
        scroll.addView(box);

        RadioGroup group = new RadioGroup(a);
        TransportPolicy.Mode[] options = {TransportPolicy.Mode.AUTO, TransportPolicy.Mode.HTTPS, TransportPolicy.Mode.QUIC};
        int[] ids = new int[options.length];
        boolean quicConfigured = QuicLabTransport.configured(a);
        TransportPolicy.Mode prior = mode(a);
        if (prior == null) prior = TransportPolicy.Mode.AUTO;
        for (int i = 0; i < options.length; i++) {
            RadioButton button = new RadioButton(a);
            ids[i] = View.generateViewId();
            button.setId(ids[i]);
            button.setText(i == 0 ? tr(a, "Auto (recommended)", "Авто (рекомендуется)") : tr(a, options[i].name() + " only", "Только " + options[i].name()));
            if (options[i] == TransportPolicy.Mode.QUIC && !quicConfigured) button.setEnabled(false);
            group.addView(button);
            if (prior == options[i]) group.check(ids[i]);
        }
        box.addView(group);
        TextView message = new TextView(a);
        message.setText(tr(a, "Applies at next connection. Forced modes never switch.",
                "Со следующего подключения. В принудительном режиме транспорт не меняется.") +
                (quicConfigured ? "" : tr(a, " No QUIC in this profile.", " В профиле нет QUIC.")));
        box.addView(message);
        AlertDialog dialog = new AlertDialog.Builder(a, R.style.MBoxDialog)
                .setTitle(tr(a, "Transport settings", "Настройки транспорта"))
                .setView(scroll).setPositiveButton(tr(a, "Save", "Сохранить"), null)
                .setNeutralButton(tr(a, "Defaults", "По умолчанию"), null)
                .setNegativeButton(tr(a, "Cancel", "Отмена"), null).create();
        dialog.setOnShowListener(ignored -> {
            dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(v -> {
                group.check(ids[0]);
            });
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
                TransportPolicy.Mode selected = TransportPolicy.Mode.AUTO;
                for (int n = 0; n < ids.length; n++) if (group.getCheckedRadioButtonId() == ids[n]) selected = options[n];
                if (selected == TransportPolicy.Mode.QUIC && !QuicLabTransport.configured(a)) {
                    message.setText(tr(a, "QUIC is not configured in this profile", "QUIC не настроен в этом профиле"));
                    return;
                }
                if (!p.edit().putString(MODE, selected.name())
                        .commit()) {
                    message.setText(tr(a, "Could not save settings", "Не удалось сохранить настройки"));
                    return;
                }
                MBoxEventLog.event(a, "USER_TRANSPORT_" + selected.name());
                dialog.dismiss();
                saved.run();
            });
        });
        dialog.show();
    }

    private static String tr(Context c, String en, String ru) { return UiLanguage.text(c, en, ru); }
    private TransportSettings() {}
    static boolean mbd3Failback(Context c) { return true; }
}
