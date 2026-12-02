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
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

/** Release-safe preferences, deliberately separate from old debug lab switches. */
final class TransportSettings {
    private static final String PREFS = "mbox-transport-settings";
    private static final String MODE = "mode-v2";
    private static final String FAILBACK = "auto-failback";

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static TransportPolicy.Mode mode(Context c) {
        String value = prefs(c).getString(MODE, null);
        if (value == null) return null;
        try { return TransportPolicy.Mode.valueOf(value); }
        catch (IllegalArgumentException invalid) { return TransportPolicy.Mode.AUTO; }
    }

    static void setMode(Context c, TransportPolicy.Mode mode) {
        if (!prefs(c).edit().putString(MODE, mode.name()).commit())
            throw new IllegalStateException("Cannot persist transport selection");
    }

    // Stable QUIC feature, enabled automatically whenever QUIC is configured.
    // HTTPS does not start a DATAGRAM lane.
    enum UdpMode { AUTO, STREAMS, DATAGRAMS }
    private static final String UDP_MODE = "udp-mode-v1";

    static UdpMode udpMode(Context c) {
        try { return UdpMode.valueOf(prefs(c).getString(UDP_MODE, UdpMode.AUTO.name())); }
        catch (IllegalArgumentException invalid) { return UdpMode.AUTO; }
    }

    // Capability and user selection are separate: datagrams() reports whether
    // this profile has a QUIC gateway; datagramsEnabled() applies the hidden mode.
    static boolean datagrams(Context c) { return QuicLabTransport.configured(c); }

    static boolean datagramsEnabled(Context c) {
        return datagrams(c) && udpMode(c) != UdpMode.STREAMS;
    }

    // Only exposed through the hidden diagnostics window (seven logo taps).
    static void showUdpMode(Activity a) {
        if (!stopped(a)) return;
        if (!QuicLabTransport.configured(a)) {
            Toast.makeText(a, tr(a, "QUIC is not configured", "QUIC не настроен"), Toast.LENGTH_LONG).show();
            return;
        }
        final UdpMode[] values = UdpMode.values();
        final String[] labels = {
                tr(a, "AUTO — DATAGRAM with STREAMS fallback (recommended)",
                        "AUTO — DATAGRAM с резервом STREAMS (рекомендуется)"),
                tr(a, "STREAMS only — reliable UDP framing",
                        "Только STREAMS — надёжные UDP-кадры"),
                tr(a, "DATAGRAM only — UDP can be lost; updated origin required",
                        "Только DATAGRAM — UDP может теряться; нужен новый origin")
        };
        new AlertDialog.Builder(a, R.style.MBoxDialog)
                .setTitle(tr(a, "UDP routing (developer)", "Передача UDP (разработчик)"))
                .setSingleChoiceItems(labels, udpMode(a).ordinal(), (dialog, selected) -> {
                    if (!stopped(a)) { dialog.dismiss(); return; }
                    if (!prefs(a).edit().putString(UDP_MODE, values[selected].name()).commit()) {
                        Toast.makeText(a, tr(a, "Could not save setting", "Не удалось сохранить"), Toast.LENGTH_LONG).show();
                        return;
                    }
                    dialog.dismiss();
                    Toast.makeText(a, tr(a, "Applies at next VPN connection",
                            "Вступит в силу при следующем подключении VPN"), Toast.LENGTH_SHORT).show();
                }).setNegativeButton(tr(a, "Cancel", "Отмена"), null).show();
    }

    static void configure(Context c, TransportPolicy policy) {
        SharedPreferences p = prefs(c);
        policy.configure(p.getBoolean(FAILBACK, true));
    }

    static void show(Activity a) {
        if (!stopped(a)) return;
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
            button.setText(i == 0 ? tr(a, "Auto (recommended)", "Авто (рекомендуется)") : options[i].name());
            if (options[i] == TransportPolicy.Mode.QUIC && !quicConfigured) button.setEnabled(false);
            group.addView(button);
            if (prior == options[i]) group.check(ids[i]);
        }
        box.addView(group);
        Switch failback = toggle(a, box, tr(a, "Automatic QUIC failback (adaptive interval)",
                "Автовозврат на QUIC (адаптивный интервал)"), p.getBoolean(FAILBACK, true));
        TextView message = new TextView(a);
        message.setText(tr(a, "Changes apply at the next connection. QUIC probes do not authenticate an MBox session.",
                "Настройки действуют со следующего подключения. Проверка QUIC не аутентифицирует сессию MBox."));
        box.addView(message);
        AlertDialog dialog = new AlertDialog.Builder(a, R.style.MBoxDialog)
                .setTitle(tr(a, "Transport settings", "Настройки транспорта"))
                .setView(scroll).setPositiveButton(tr(a, "Save", "Сохранить"), null)
                .setNeutralButton(tr(a, "Defaults", "По умолчанию"), null)
                .setNegativeButton(tr(a, "Cancel", "Отмена"), null).create();
        dialog.setOnShowListener(ignored -> {
            dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(v -> {
                group.check(ids[0]); failback.setChecked(true);
            });
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
                if (!stopped(a)) { dialog.dismiss(); return; }
                TransportPolicy.Mode selected = TransportPolicy.Mode.AUTO;
                for (int n = 0; n < ids.length; n++) if (group.getCheckedRadioButtonId() == ids[n]) selected = options[n];
                if (selected == TransportPolicy.Mode.QUIC && !QuicLabTransport.configured(a)) {
                    message.setText(tr(a, "QUIC is not configured in this profile", "QUIC не настроен в этом профиле"));
                    return;
                }
                if (!p.edit().putString(MODE, selected.name())
                        .putBoolean(FAILBACK, failback.isChecked()).commit()) {
                    message.setText(tr(a, "Could not save settings", "Не удалось сохранить настройки"));
                    return;
                }
                dialog.dismiss();
            });
        });
        dialog.show();
    }

    private static boolean stopped(Activity a) {
        if (MBoxVpnService.getState() == MBoxVpnService.State.STOPPED) return true;
        Toast.makeText(a, tr(a, "Disconnect VPN before changing transport settings", "Отключите VPN перед изменением настроек транспорта"), Toast.LENGTH_LONG).show();
        return false;
    }

    private static Switch toggle(Activity a, LinearLayout box, String title, boolean checked) {
        Switch control = new Switch(a);
        control.setText(title);
        control.setChecked(checked);
        box.addView(control);
        return control;
    }

    private static String tr(Context c, String en, String ru) { return UiLanguage.text(c, en, ru); }
    private TransportSettings() {}
    static boolean mbd3Failback(Context c) { return prefs(c).getBoolean(FAILBACK, true); }

    static ProtocolRecovery.Mode protocolMode(Context c) {
        try { return ProtocolRecovery.Mode.valueOf(prefs(c).getString("protocol-v2", "AUTO")); }
        catch (IllegalArgumentException invalid) { return ProtocolRecovery.Mode.AUTO; }
    }

    static String protocolLabel(Context c) { return protocolMode(c).name(); }

    static void showProtocol(Activity a) {
        if (!stopped(a)) return;
        ProtocolRecovery.Mode[] modes = ProtocolRecovery.Mode.values();
        new AlertDialog.Builder(a, R.style.MBoxDialog)
                .setTitle(tr(a, "MBD protocol (developer)", "Протокол MBD (разработчик)"))
                .setSingleChoiceItems(new String[]{"AUTO — MBD3 / MBD2 fallback", "MBD3 only", "MBD2 only"}, protocolMode(a).ordinal(),
                        (dialog, which) -> {
                            if (stopped(a)) prefs(a).edit().putString("protocol-v2", modes[which].name()).commit();
                            dialog.dismiss();
                        })
                .setNegativeButton(android.R.string.cancel, null).show();
    }

}
