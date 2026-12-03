package io.mbox.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.net.Network;
import android.text.Editable;
import android.text.TextWatcher;
import android.widget.ArrayAdapter;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.TextView;
import android.widget.Toast;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.concurrent.atomic.AtomicBoolean;
import io.mbox.android.ReleaseUpdates.Offer;

/** One-shot diagnostics, compiled only with -PmboxDiagnostics=true. */
final class UpdateTest {
    static final boolean ENABLED = true;
    static TestRun currentRun() { return testRun; }
    private static final String NEXT_TEST = "next_test_tag";
    private static final AtomicBoolean testListInFlight = new AtomicBoolean();
    private static volatile TestRun testRun;

    static final class TestRun {
        volatile Offer offer;
    }

    static boolean isOffer(Offer offer) {
        TestRun run = testRun;
        return run != null && offer != null && offer == run.offer;
    }

    static void endTest(Offer offer) {
        if (isOffer(offer)) testRun = null;
    }

    private static String tr(Activity a, String en, String ru) {
        return UiLanguage.text(a, en, ru);
    }

    // Explicit developer action only. Reuse the real release parser and physical network.
    static void choose(Activity a) {
        if (!ReleaseUpdates.production(a) || UpdateDownload.busy() || !testListInFlight.compareAndSet(false, true)) return;
        new Thread(() -> {
            try {
                Network network = ReleaseUpdates.updateNetwork(a);
                if (network == null) throw new IllegalStateException("No update network");
                ArrayList<Offer> offers = new ArrayList<>();
                boolean limited = true;
                // Explicit action only: bounded pagination, at most 10 requests / 300 releases.
                for (int page = 1; page <= 10; page++) {
                    JSONArray releases = new JSONArray(ReleaseUpdates.get(a, network,
                            ReleaseUpdates.API + "?per_page=30&page=" + page, false));
                    for (int i = 0; i < releases.length(); i++) {
                        Offer offer = ReleaseUpdates.parse(releases.optJSONObject(i));
                        if (offer != null) offers.add(offer);
                    }
                    if (releases.length() < 30) { limited = false; break; }
                }
                offers.sort((x, y) -> ReleaseVersion.newer(x.tag, y.tag) ? -1
                        : ReleaseVersion.newer(y.tag, x.tag) ? 1 : 0);
                boolean capped = limited;
                a.runOnUiThread(() -> {
                    testListInFlight.set(false);
                    if (a.isFinishing() || a.isDestroyed()) return;
                    if (offers.isEmpty()) {
                        Toast.makeText(a, tr(a, "No releases found", "Релизы не найдены"), Toast.LENGTH_LONG).show();
                        return;
                    }
                    showPicker(a, offers, capped);
                });
            } catch (Exception failure) {
                testListInFlight.set(false);
                a.runOnUiThread(() -> {
                    if (!a.isFinishing() && !a.isDestroyed())
                        Toast.makeText(a, tr(a, "Release discovery failed: check network and Lockdown", "Не удалось получить релизы: проверьте сеть и Lockdown"), Toast.LENGTH_LONG).show();
                });
            }
        }, "MBox-update-test-list").start();
    }

    // Consume the persisted tag before requesting metadata. Never persist a simulated offer.
    static void begin(Activity a) {
        testRun = null;
        if (!ReleaseUpdates.production(a)) return;
        SharedPreferences p = ReleaseUpdates.prefs(a);
        String tag = p.getString(NEXT_TEST, "");
        if (tag.isEmpty() || !p.edit().remove(NEXT_TEST).commit() || !ReleaseVersion.valid(tag)) return;
        TestRun run = new TestRun();
        testRun = run;
        Context app = a.getApplicationContext();
        new Thread(() -> {
            try {
                Network network = ReleaseUpdates.updateNetwork(app);
                if (network == null) throw new IllegalStateException("No update network");
                Offer offer = ReleaseUpdates.parse(new JSONObject(ReleaseUpdates.get(app, network, ReleaseUpdates.API + "/tags/" + tag, false)));
                if (offer == null || !tag.equals(offer.tag) || !ReleaseUpdates.networkUsable(app, network))
                    throw new IllegalStateException("Invalid release metadata");
                if (testRun == run) {
                    if (!UpdateDownload.resetForTest()) throw new IllegalStateException("Download busy");
                    run.offer = offer;
                    MBoxEventLog.event(app, "UPDATE_TEST_OFFER");
                }
            } catch (Exception failure) {
                if (testRun != run) return;
                testRun = null;
                MBoxEventLog.event(app, "UPDATE_TEST_DISCOVERY_FAILED");
                a.runOnUiThread(() -> {
                    if (!a.isFinishing() && !a.isDestroyed())
                        Toast.makeText(a, tr(a, "Update test failed: check network and Lockdown", "Тест обновления не удался: проверьте сеть и Lockdown"), Toast.LENGTH_LONG).show();
                });
            }
        }, "MBox-update-test").start();
    }

    private static void showPicker(Activity a, ArrayList<Offer> offers, boolean capped) {
        AlertDialog.Builder builder = new AlertDialog.Builder(a, R.style.MBoxDialog);
        Context themed = builder.getContext();
        LinearLayout layout = new LinearLayout(themed);
        layout.setOrientation(LinearLayout.VERTICAL);
        int pad = Math.round(20 * a.getResources().getDisplayMetrics().density);
        layout.setPadding(pad, 0, pad, 0);
        EditText search = new EditText(themed);
        search.setSingleLine(true);
        search.setHint(tr(a, "Search versions", "Поиск версии"));
        layout.addView(search, new LinearLayout.LayoutParams(-1, -2));
        if (capped) {
            TextView note = new TextView(themed);
            note.setText(tr(a, "Showing up to 300 recent releases", "Показано до 300 последних релизов"));
            layout.addView(note);
        }
        ListView list = new ListView(themed);
        int height = Math.min(pad * 18, a.getResources().getDisplayMetrics().heightPixels / 2);
        layout.addView(list, new LinearLayout.LayoutParams(-1, height));
        ArrayAdapter<String> adapter = new ArrayAdapter<>(themed, android.R.layout.simple_list_item_1);
        list.setAdapter(adapter);
        ArrayList<Offer> visible = new ArrayList<>();
        java.util.function.Consumer<String> filter = query -> {
            String q = query.trim().toLowerCase(java.util.Locale.ROOT);
            visible.clear();
            adapter.setNotifyOnChange(false);
            adapter.clear();
            for (Offer offer : offers) {
                if (!offer.tag.toLowerCase(java.util.Locale.ROOT).contains(q)) continue;
                visible.add(offer);
                adapter.add(offer.tag + (offer.downloadable() ? "" : tr(a,
                        " (APK/SHA-256 unavailable)", " (нет APK/SHA-256)")));
            }
            adapter.notifyDataSetChanged();
        };
        filter.accept("");
        search.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int start, int count, int after) { }
            public void onTextChanged(CharSequence s, int start, int before, int count) { filter.accept(s.toString()); }
            public void afterTextChanged(Editable s) { }
        });
        AlertDialog dialog = builder.setTitle(tr(a, "Test update on next launch", "Тест обновления при следующем запуске"))
                .setView(layout).setNegativeButton(tr(a, "Cancel", "Отмена"), null).create();
        list.setOnItemClickListener((parent, view, index, id) -> {
            if (UpdateDownload.busy()) return;
            if (!ReleaseUpdates.prefs(a).edit().putString(NEXT_TEST, visible.get(index).tag).commit()) {
                Toast.makeText(a, tr(a, "Unable to save test", "Не удалось сохранить тест"), Toast.LENGTH_LONG).show();
                return;
            }
            testRun = null;
            dialog.dismiss();
            a.finishAndRemoveTask();
        });
        layout.setFocusableInTouchMode(true);
        layout.requestFocus();
        dialog.show();
    }

    private UpdateTest() {}
}
