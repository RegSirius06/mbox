package io.mbox.android;
// MBOX_BETA43_RELEASE_CONSISTENCY9
// MBOX_BETA43_THEME_BRAND8

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.drawable.GradientDrawable;
import android.graphics.Typeface;
import android.graphics.Color;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffXfermode;
import android.graphics.RectF;
import android.net.Uri;
import android.net.VpnService;
import android.os.Build;
import android.provider.Settings;
import android.app.NotificationManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageButton;
import android.widget.LinearLayout;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.ScrollView;
import android.widget.TextView;

public class MainActivity extends Activity {
    private static final int VPN_REQUEST = 1001;
    private static final int NOTIFICATION_REQUEST = 1002;
    private static final int LAB_PROFILE_FILE_REQUEST = 1003;
    private static final int EVENT_LOG_EXPORT_REQUEST = 1004;
    private static final int MAX_LAB_PROFILE_FILE = 64 * 1024;

    final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable refreshTask = new Runnable() {
        @Override
        public void run() {
            refreshUi();
            handler.postDelayed(this, 1000);
        }
    };

    private EditText link;
    private TextView profile, provider;
    private TextView status, eyebrow;
    private final Runnable phaseUpdate = this::refreshVisibleProgress;
    private void refreshVisibleProgress() {
        if (currentPage != Page.HOME || status == null || !hasWindowFocus()) return;
        MBoxVpnService.State state = MBoxVpnService.getState();
        if (state == MBoxVpnService.State.CONNECTED || !status.isClickable()) refreshUi();
        else refreshProgress(state);
    }
    private TextView subscriptionStatus;
    private boolean subscriptionConnecting;
    private boolean connectPending;
    private long connectRequestedAt;
    private Button connectButton;
    private Button disconnectButton;
    private ImageButton reconnectButton;
    private long reconnectEnabledAt;
    private Button updateProfileButton;
    private boolean compactUi;
    enum Page { HOME, SETTINGS, ADVANCED, PROFILES, PROFILE_PICKER, SUBSCRIPTIONS, LANGUAGE, DELETE_PROFILE, TRAFFIC, NOTIFICATIONS, NOTIFICATION_HELP }
    private Page currentPage = Page.HOME;
    private Page pickerReturnPage = Page.HOME;
    private ProfileLatency.Job profilePickerJob;
    private android.widget.ExpandableListView profilePickerList;

    private static final int LAST_HOME_FOCUS = 5;
    private View homeChooseProfileTarget, homeTrafficTarget, homeProfilesTarget, homeSettingsTarget;
    private View profileSubscriptionsTarget, profileLocationTarget, profileClipboardTarget, profileAddTarget;
    private View settingsTransportTarget, settingsNotificationsTarget;
    private boolean guideVisible;
    private int guideStep, guideFocus;
    private FrameLayout guideOverlay;
    private final UpdatePanel.DialogController updates = new UpdatePanel.DialogController(this);

    String uiMessage = "";

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                    android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::handleBack);
        }
        MBoxEventLog.event(this, "APP_OPEN");
        buildUi();
        ReleaseUpdates.dismiss(this);
        Intent incoming = getIntent();
        if (incoming != null && StabilitySettings.ACTION_OFFER.equals(incoming.getAction())) {
            StabilitySettings.choose(this, this::buildUi);
        } else if (incoming != null && MBoxTileService.ACTION_CONNECT_FROM_TILE.equals(incoming.getAction())) {
            requestVpn();
        } else {
            handleIntent(incoming);
            if (shouldOfferGuide(incoming)) { showGuide(); return; }
        }
        maybeRequestNotificationPermission();
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (intent != null && MBoxTileService.ACTION_CONNECT_FROM_TILE.equals(intent.getAction())) {
            buildUi();
            if (MBoxVpnService.getState() == MBoxVpnService.State.STOPPED) requestVpn();
            return;
        }
        if (intent != null && StabilitySettings.ACTION_OFFER.equals(intent.getAction())) {
            buildUi();
            StabilitySettings.choose(this, this::buildUi);
            return;
        }
        if (intent != null && (MBoxVpnService.ACTION_OPEN_STATUS.equals(intent.getAction())
                || "android.service.quicksettings.action.QS_TILE_PREFERENCES".equals(intent.getAction()))) {
            buildUi();
            return;
        }
        handleIntent(intent);
        if (shouldOfferGuide(intent)) showGuide();
    }

    @Override
    protected void onStart() { super.onStart(); MBoxEventLog.event(this, "APP_FOREGROUND"); updates.start(); }

    @Override
    protected void onStop() { updates.stop(); MBoxEventLog.event(this, "APP_BACKGROUND"); super.onStop(); }

    @Override
    protected void onResume() {
        super.onResume();
        ConnectionSteps.changed = () -> {
            if (!handler.hasCallbacks(phaseUpdate)) handler.postDelayed(phaseUpdate, 100);
        };
        handler.post(refreshTask);
        if (!guideVisible || guideOverlay == null || guideOverlay.getParent() == null) {
            if (currentPage == Page.NOTIFICATIONS) NotificationSettings.show(this);
        }
        // Preserve the RC2 updater route, including the platform Lockdown guard.
        ReleaseUpdates.maybeCheck(this);
        // Refresh on resume is opt-in. The default avoids direct DNS before TUN.
        if (getSharedPreferences("mbox-stability", MODE_PRIVATE).getBoolean("refresh_offline", false)
                && !MBoxVpnService.hasUpdateService() && SubscriptionStore.isConfigured(this)
                && MBoxVpnService.getState() == MBoxVpnService.State.STOPPED) {
            refreshSubscription(false);
        }
    }

    @Override
    protected void onPause() {
        ConnectionSteps.changed = null;
        handler.removeCallbacks(phaseUpdate);
        handler.removeCallbacks(refreshTask);
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        cancelProfilePickerMeasurement();
        super.onDestroy();
    }

    // MBOX_BETA43_UX_LANGUAGE: preference is app-local, without VPN restart.
    String ui(String english) { return UiLanguage.text(this, english); }

    private long packageUpdateTime() {
        try {
            return getPackageManager().getPackageInfo(getPackageName(), 0).lastUpdateTime;
        } catch (PackageManager.NameNotFoundException unavailable) { return 0L; }
    }

    private boolean shouldOfferGuide(Intent intent) {
        if (guideVisible || (intent != null && (!Intent.ACTION_MAIN.equals(intent.getAction())
                || intent.getData() != null))) return false;
        // A signed APK can replace another build with the same versionCode.
        long update = packageUpdateTime();
        return update > 0 && getSharedPreferences("mbox-guide", MODE_PRIVATE)
                .getLong("seen_update", 0L) != update;
    }

    private void finishGuide() {
        guideVisible = false;
        cancelProfilePickerMeasurement();
        guideOverlay = null;
        long update = packageUpdateTime();
        if (update > 0) getSharedPreferences("mbox-guide", MODE_PRIVATE).edit()
                .putLong("seen_update", update).apply();
        buildUi();
        maybeRequestNotificationPermission();
    }

    private void showGuide() {
        guideStep = 0;
        guideFocus = 0;
        guideVisible = true;
        renderGuide();
    }

    private void renderGuide() {
        if (!guideVisible || isFinishing() || isDestroyed()) return;
        if (currentPage == Page.PROFILE_PICKER) cancelProfilePickerMeasurement();
        View target = null;
        String title;
        String body;
        if (guideStep == 0) {
            buildUi();
            title = UiLanguage.text(this, "1/5 · Welcome to MBox", "1/5 · Добро пожаловать в MBox");
            body = UiLanguage.text(this,
                    "This short tour introduces the real MBox screens. You can skip it now and reopen it later in Settings.",
                    "Это короткое знакомство с настоящими экранами MBox. Его можно пропустить и повторно открыть в настройках.");
        } else if (guideStep == 1) {
            buildUi();
            title = UiLanguage.text(this, "2/5 · Participation in testing", "2/5 · Участие в тестировании");
            body = UiLanguage.text(this,
                    "Prereleases may contain bugs. When enabled, MBox includes prereleases in update checks. When disabled, stable releases are preferred; prereleases may still be offered if no stable release exists.",
                    "В предварительных версиях возможны ошибки. При включении MBox учитывает предварительные версии. При выключении предпочтение отдаётся стабильным, но предварительные версии всё ещё могут предлагаться, если стабильных нет.");
        } else if (guideStep == 2) {
            buildUi();
            title = UiLanguage.text(this, "3/5 · Connection maintenance", "3/5 · Поддержание соединения");
            body = UiLanguage.text(this,
                    "Passive checks run on demand. Active maintenance performs periodic authenticated checks and background recovery, but may use more battery and mobile data.",
                    "Пассивный режим проверяет соединение по запросу. Активный периодически выполняет аутентифицированные проверки и фоновое восстановление, но может расходовать больше батареи и мобильного трафика.");
        } else if (guideStep == 3) {
            buildUi();
            View[] targets = {connectButton, homeChooseProfileTarget, reconnectButton,
                    homeTrafficTarget, homeProfilesTarget, homeSettingsTarget};
            String[] descriptions = {
                    UiLanguage.text(this, "Use the main button to start or stop the VPN.", "Главная кнопка включает и отключает VPN."),
                    UiLanguage.text(this, "Choose profile opens your saved connections.", "Нажмите «Выбрать профиль», чтобы открыть список сохранённых подключений."),
                    UiLanguage.text(this, "Tap the two arrows to reconnect with the same profile. Dimmed arrows mean a connection attempt is in progress or unavailable.",
                            "Нажмите на две стрелки, чтобы переподключиться с тем же профилем. Если стрелки приглушены, дождитесь окончания попытки или появления сети."),
                    UiLanguage.text(this,
                            "Traffic statistics shows app usage on this device. Filter by time, transport or network. Clearing these figures does not reset the server quota.",
                            "В «Статистике трафика» виден расход приложений на этом устройстве. Выберите период, транспорт или сеть. Очистка статистики не сбрасывает лимит на сервере."),
                    UiLanguage.text(this, "Open Profiles to import a subscription or manage saved locations.", "В разделе «Профили» можно добавить подписку и управлять сохранёнными локациями."),
                    UiLanguage.text(this, "Settings contains connection maintenance, update preferences, language and bug reporting.", "В настройках находятся поддержание соединения, обновления, язык и отправка отчёта об ошибке.")
            };
            target = targets[Math.min(guideFocus, targets.length - 1)];
            if (target == connectButton && connectButton.getVisibility() == View.GONE)
                target = disconnectButton;
            title = UiLanguage.text(this, guideFocus == 0 ? "4/5 · Home screen" : "Home screen",
                    guideFocus == 0 ? "4/5 · Главный экран" : "Главный экран");
            body = descriptions[Math.min(guideFocus, descriptions.length - 1)];
        } else {
            if (guideFocus < 2) {
                showGuidePicker(guideFocus == 1);
                target = profilePickerList;
                body = guideFocus == 0 ? UiLanguage.text(this,
                        "Expand a subscription and tap a location to select it. The green dot marks the selected profile. This is a read-only example.",
                        "Раскройте подписку и нажмите на локацию для выбора. Зелёная точка отмечает выбранный профиль. Это учебный пример.")
                        : UiLanguage.text(this,
                        "Measure QUIC / HTTPS checks the response time of subscription locations. Results appear below each location; smaller is faster. Android Lockdown can prevent the check. The numbers here are examples, not actual measurements.",
                        "Проверить QUIC / HTTPS измеряет задержку локаций подписки. Результаты появляются под каждой локацией: меньше — быстрее. Android Lockdown может не разрешить проверку. Здесь показаны условные значения.");
            } else if (guideFocus == 6 || guideFocus == 7) {
                showSettingsHome();
                target = guideFocus == 6 ? settingsTransportTarget : settingsNotificationsTarget;
                body = guideFocus == 6 ? UiLanguage.text(this,
                        "Choose transport independently. AUTO switches when needed. Force QUIC or HTTPS to test a route. An unavailable forced route keeps retrying without switching.\nAUTO + Active / AUTO + Passive\nQUIC + Active / QUIC + Passive\nHTTPS + Active / HTTPS + Passive",
                        "Транспорт выбирается независимо. AUTO меняет путь при необходимости. Для проверки выберите только QUIC или HTTPS. При сбое клиент повторит попытку без смены транспорта.\nAUTO + Active / AUTO + Passive\nQUIC + Active / QUIC + Passive\nHTTPS + Active / HTTPS + Passive")
                        : UiLanguage.text(this,
                        "Notifications contains permissions, stability recommendations, recovery warnings and banner tests. Recovery grace delays only the warning (1, 5, 15 or 30 minutes). To save a TXT report, open Settings → Bug reporting → Export event logs.",
                        "В разделе уведомлений находятся разрешения, рекомендации по стабильности, предупреждения о восстановлении и тесты баннеров. Задержка предупреждения (1, 5, 15 или 30 минут) не ограничивает восстановление. TXT можно сохранить через Настройки → Сообщить об ошибке → Экспорт журнала событий.");
            } else if (guideFocus == 8) {
                NotificationSettings.show(this);
                body = UiLanguage.text(this,
                        "Test both alert channels and check whether a banner appears at the top of the screen. If not, enable floating notifications in Android. Open this page to test and change settings yourself.",
                        "Проверьте оба канала: баннер должен появиться сверху экрана. Если нет, разрешите всплывающие уведомления в Android. Откройте эту страницу, чтобы провести тест и настроить уведомления самостоятельно.");
            } else {
                showProfileHub();
                View[] targets = {profileSubscriptionsTarget, profileLocationTarget,
                        profileClipboardTarget, profileAddTarget};
                String[] descriptions = {
                        UiLanguage.text(this,
                                "Refresh your subscription to see the latest limits on Home. The server sets your data allowance and expiry date. If access ends, ask your administrator about renewal.",
                                "Обновите подписку, чтобы увидеть актуальные лимиты на главном экране. Сервер задаёт объём трафика и срок доступа. Условия продления уточните у администратора."),
                        UiLanguage.text(this, "Change location opens the full list of saved connections. You can expand subscriptions and measure QUIC / HTTPS response time.", "Сменить локацию открывает полный список подключений. Подписки можно раскрывать, а для профилей — измерять время ответа QUIC / HTTPS."),
                        UiLanguage.text(this, "Import from clipboard reads a copied mbox:// profile or HTTPS subscription link.", "Импорт из буфера читает скопированную ссылку профиля mbox:// или HTTPS-подписки."),
                        UiLanguage.text(this, "Add connection lets you paste a profile link or a subscription URL. Importing is separate from selecting a saved connection.", "Добавить подключение позволяет вставить ссылку профиля или URL подписки. Импорт не смешан с выбором уже сохранённого подключения.")
                };
                target = targets[guideFocus - 2];
                body = descriptions[guideFocus - 2];
            }
            title = guideFocus == 1 ? UiLanguage.text(this, "Measure latency", "Измерение задержки")
                    : guideFocus >= 7 ? UiLanguage.text(this, "Notifications", "Уведомления")
                    : UiLanguage.text(this, guideFocus == 0 ? "5/5 · Profiles & settings" : "Profiles & settings",
                            guideFocus == 0 ? "5/5 · Профили и настройки" : "Профили и настройки");
        }
        final View focus = target;
        final String cardTitle = title;
        final String cardBody = body;
        final int step = guideStep, position = guideFocus;
        ViewGroup content = findViewById(android.R.id.content);
        View page = content == null ? null : content.getChildAt(0);
        if (page != null) content.post(() -> {
            if (guideVisible && !isFinishing() && !isDestroyed()
                    && guideStep == step && guideFocus == position && content.getChildAt(0) == page)
                installGuideOverlay(focus, cardTitle, cardBody);
        });
    }

    private void guideNext() {
        if (guideStep < 3) {
            guideStep++;
            guideFocus = 0;
        } else if (guideStep == 3 && guideFocus < LAST_HOME_FOCUS) {
            guideFocus++;
        } else if (guideStep == 3) {
            guideStep = 4;
            guideFocus = 0;
        } else if (guideFocus < 8) {
            guideFocus++;
        } else {
            finishGuide();
            return;
        }
        renderGuide();
    }

    private void guideBack() {
        if (guideStep == 0) {
            finishGuide();
            return;
        }
        if (guideFocus > 0) {
            guideFocus--;
        } else if (guideStep == 4) {
            guideStep = 3;
            guideFocus = LAST_HOME_FOCUS;
        } else {
            guideStep--;
            guideFocus = 0;
        }
        renderGuide();
    }

    private void installGuideOverlay(View target, String title, String body) {
        ViewGroup content = findViewById(android.R.id.content);
        if (content == null || content.getChildCount() == 0) return;
        View page = content.getChildAt(0);
        content.removeView(page);

        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(getColor(R.color.mbox_bg));
        frame.addView(page, new FrameLayout.LayoutParams(-1, -1));
        GuideScrim scrim = new GuideScrim(target);
        frame.addView(scrim, new FrameLayout.LayoutParams(-1, -1));
        LinearLayout card = guideCard(title, body);
        FrameLayout.LayoutParams cardParams = new FrameLayout.LayoutParams(-1, -2);
        cardParams.leftMargin = dp(18);
        cardParams.rightMargin = dp(18);
        cardParams.topMargin = dp(56);
        cardParams.bottomMargin = dp(30);
        boolean preview = guideStep == 4 && (guideFocus < 2 || guideFocus == 8);
        cardParams.gravity = target == null && !preview ? Gravity.CENTER : Gravity.BOTTOM;
        ScrollView cardScroll = new ScrollView(this);
        cardScroll.addView(card);
        frame.addView(cardScroll, cardParams);
        content.addView(frame, new ViewGroup.LayoutParams(-1, -1));
        guideOverlay = frame;

        frame.post(() -> {
            if (guideOverlay != frame || target == null || preview) return;
            target.requestRectangleOnScreen(new android.graphics.Rect(0, 0, target.getWidth(), target.getHeight()));
            RectF focus = scrim.focusRect();
            if (focus != null) {
                cardParams.gravity = focus.centerY() < frame.getHeight() / 2f ? Gravity.BOTTOM : Gravity.TOP;
                cardScroll.setLayoutParams(cardParams);
                scrim.invalidate();
            }
        });
    }

    private LinearLayout guideCard(String title, String body) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(18), dp(18), dp(18), dp(14));
        GradientDrawable background = new GradientDrawable();
        background.setColor(getColor(R.color.mbox_surface));
        background.setCornerRadius(dp(20));
        background.setStroke(dp(1), getColor(R.color.mbox_accent));
        card.setBackground(background);
        TextView heading = new TextView(this);
        heading.setText(title);
        heading.setTextSize(17);
        heading.setTypeface(null, Typeface.BOLD);
        heading.setTextColor(getColor(R.color.mbox_text));
        card.addView(heading);
        TextView explanation = new TextView(this);
        explanation.setText(body);
        explanation.setTextSize(14);
        explanation.setLineSpacing(dp(3), 1f);
        explanation.setTextColor(getColor(R.color.mbox_muted));
        LinearLayout.LayoutParams explanationParams = new LinearLayout.LayoutParams(-1, -2);
        explanationParams.topMargin = dp(8);
        card.addView(explanation, explanationParams);

        if (guideStep == 1) {
            if (ReleaseUpdates.production(this)) {
                Button stable = guideChoiceButton(UiLanguage.text(this, "Stable preferred", "Стабильные"), !ReleaseUpdates.beta(this));
                stable.setOnClickListener(v -> { ReleaseUpdates.setBeta(this, false); renderGuide(); });
                Button prerelease = guideChoiceButton(UiLanguage.text(this, "Include prereleases", "Предварительные"), ReleaseUpdates.beta(this));
                prerelease.setOnClickListener(v -> { ReleaseUpdates.setBeta(this, true); renderGuide(); });
                GuideButtons.add(this, card, stable, prerelease);
            } else {
                TextView unavailable = guideHint(UiLanguage.text(this, "Update channel selection is available in the production app.", "Выбор канала обновлений доступен в production-сборке."));
                card.addView(unavailable);
            }
        } else if (guideStep == 2) {
            Button passive = guideChoiceButton(UiLanguage.text(this, "Passive", "Пассивный"), !StabilitySettings.active(this));
            passive.setOnClickListener(v -> StabilitySettings.set(this, false, this::renderGuide));
            Button active = guideChoiceButton(UiLanguage.text(this, "Active", "Активный"), StabilitySettings.active(this));
            active.setOnClickListener(v -> StabilitySettings.set(this, true, this::renderGuide));
            GuideButtons.add(this, card, passive, active);
        } else if (guideStep == 4 && guideFocus == 8) {
            NotificationSettings.addGuideAction(this, card);
        }
        Button back = guideActionButton(UiLanguage.text(this, "Back", "Назад"), false);
        back.setEnabled(guideStep > 0);
        back.setOnClickListener(v -> guideBack());
        Button skip = guideActionButton(UiLanguage.text(this, "Skip", "Пропустить"), false);
        skip.setOnClickListener(v -> finishGuide());
        boolean last = guideStep == 4 && guideFocus == 8;
        Button next = guideActionButton(UiLanguage.text(this, last ? "Done" : "Next", last ? "Готово" : "Далее"), true);
        next.setOnClickListener(v -> guideNext());
        GuideButtons.add(this, card, back, skip, next);
        return card;
    }

    private TextView guideHint(String value) {
        TextView hint = new TextView(this);
        hint.setText(value);
        hint.setTextSize(13);
        hint.setTextColor(getColor(R.color.mbox_muted));
        hint.setPadding(0, dp(12), 0, 0);
        return hint;
    }

    private Button guideChoiceButton(String label, boolean selected) {
        Button button = guideActionButton(label, selected);
        button.setTextSize(12);
        return button;
    }

    Button guideActionButton(String label, boolean primary) {
        Button button = new Button(this);
        button.setText(label);
        button.setAllCaps(false);
        button.setTextSize(13);
        button.setMinHeight(dp(48));
        button.setTextColor(getColor(primary ? R.color.mbox_on_primary_bg : R.color.mbox_text));
        GradientDrawable background = new GradientDrawable();
        background.setColor(getColor(primary ? R.color.mbox_primary_bg : R.color.mbox_surface_alt));
        background.setCornerRadius(dp(13));
        if (!primary) background.setStroke(dp(1), getColor(R.color.mbox_border));
        button.setBackground(background);
        button.setBackgroundTintList(null);
        return button;
    }

    private final class GuideScrim extends View {
        private final View target;
        private final Paint clear = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint outline = new Paint(Paint.ANTI_ALIAS_FLAG);
        GuideScrim(View target) {
            super(MainActivity.this);
            this.target = target;
            setLayerType(View.LAYER_TYPE_SOFTWARE, null);
            setClickable(true);
            clear.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.CLEAR));
            outline.setColor(getColor(R.color.mbox_accent));
            outline.setStyle(Paint.Style.STROKE);
            outline.setStrokeWidth(dp(2));
        }
        RectF focusRect() {
            if (target == null || target.getWidth() == 0 || target.getHeight() == 0) return null;
            int[] view = new int[2], host = new int[2];
            target.getLocationOnScreen(view);
            getLocationOnScreen(host);
            float pad = dp(7);
            return new RectF(view[0] - host[0] - pad, view[1] - host[1] - pad,
                    view[0] - host[0] + target.getWidth() + pad,
                    view[1] - host[1] + target.getHeight() + pad);
        }
        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            int layer = canvas.saveLayer(0, 0, getWidth(), getHeight(), null);
            canvas.drawColor(0xC9000000);
            RectF focus = focusRect();
            if (focus != null) canvas.drawRoundRect(focus, dp(15), dp(15), clear);
            canvas.restoreToCount(layer);
            if (focus != null) canvas.drawRoundRect(focus, dp(15), dp(15), outline);
        }
    }

    private void buildUi() {
        currentPage = Page.HOME;
        homeChooseProfileTarget = homeProfilesTarget = homeSettingsTarget = null;
        // Debug and release must have the same user-facing home screen.
        // Laboratory actions, if available, live behind Settings.
        compactUi = true;
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(getColor(R.color.mbox_bg));
        scroll.setFillViewport(true);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(20), dp(24), dp(20), dp(24));

        TextView title = new TextView(this);
        title.setText(ui("MBox"));
        title.setTextSize(28);

        profile = new TextView(this);
        profile.setContentDescription(ui("Open profiles and subscriptions"));
        profile.setOnClickListener(v -> showProfileHub());
        status = new TextView(this);
        subscriptionStatus = new TextView(this);
        subscriptionStatus.setTextSize(12);
        subscriptionStatus.setGravity(Gravity.CENTER);

        connectButton = new Button(this);
        connectButton.setText(ui("Connect"));
        connectButton.setOnClickListener(v -> {
            if (MBoxVpnService.getState() == MBoxVpnService.State.STOPPED && SubscriptionStore.needsAccessCheck(this)) updateActiveProfile();
            else requestVpn();
        });

        disconnectButton = new Button(this);
        disconnectButton.setText(ui("Disconnect"));
        disconnectButton.setOnClickListener(v -> {
            Intent intent = new Intent(this, MBoxVpnService.class)
                    .setAction(MBoxVpnService.ACTION_STOP);
            startService(intent);
        });

        updateProfileButton = new Button(this);
        updateProfileButton.setOnClickListener(v -> updateActiveProfile());

        Button clipboardButton = new Button(this);
        clipboardButton.setText(ui("Import from clipboard"));
        clipboardButton.setOnClickListener(v -> importFromClipboard());

        TextView manualLabel = new TextView(this);
        manualLabel.setText(ui("Manual import"));

        link = new EditText(this);
        link.setHint(ui("mbox://…"));
        link.setMinLines(2);
        link.setMaxLines(4);
        link.setHorizontallyScrolling(false);
        link.setVerticalScrollBarEnabled(true);
        link.setInputType(InputType.TYPE_CLASS_TEXT |
                InputType.TYPE_TEXT_FLAG_MULTI_LINE |
                InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);

        Button importButton = new Button(this);
        importButton.setText(ui("Import pasted link"));
        importButton.setOnClickListener(v -> importLink(link.getText().toString()));

        if (compactUi) {
            // MBOX_COMPACT_HOME_V2: one primary action, one settings action.
            root.setGravity(Gravity.CENTER_HORIZONTAL);
            root.setBackgroundColor(getColor(R.color.mbox_bg));
            root.setPadding(dp(24), dp(48), dp(24), dp(32));

            eyebrow = new TextView(this);
            eyebrow.setTextSize(11);
            eyebrow.setLetterSpacing(0.16f);
            eyebrow.setGravity(Gravity.CENTER);
            root.addView(eyebrow);

            title.setTextSize(42);
            title.setTypeface(null, Typeface.BOLD);
            title.setTextColor(getColor(R.color.mbox_text));
            title.setGravity(Gravity.CENTER);
            title.setPadding(0, dp(10), 0, dp(8));
            root.addView(title);

            TextView lead = new TextView(this);
            lead.setText(ui("Your connection, under your control."));
            lead.setTextSize(14);
            lead.setGravity(Gravity.CENTER);
            lead.setTextColor(Color.rgb(165, 180, 199));
            root.addView(lead);

            LinearLayout panel = new LinearLayout(this);
            panel.setOrientation(LinearLayout.VERTICAL);
            panel.setGravity(Gravity.CENTER_HORIZONTAL);
            panel.setPadding(dp(20), dp(25), dp(20), dp(25));
            GradientDrawable panelBackground = new GradientDrawable();
            panelBackground.setColor(getColor(R.color.mbox_surface));
            panelBackground.setCornerRadius(dp(24));
            panelBackground.setStroke(dp(1), getColor(R.color.mbox_border));
            panel.setBackground(panelBackground);

            profile.setGravity(Gravity.CENTER);
            profile.setTextSize(14);
            profile.setTextColor(getColor(R.color.mbox_text));
            subscriptionStatus.setTextColor(getColor(R.color.mbox_muted));
            status.setGravity(Gravity.CENTER);
            status.setTextSize(19);
            status.setTypeface(null, Typeface.BOLD);
            status.setPadding(0, dp(12), 0, dp(8));
            provider = ProfileActions.addHeading(this, panel, profile, subscriptionStatus);
            // Profile selector is one tap away; visible copy is "Choose profile", not "Choose location / profile".
            Button chooseLocation = new Button(this);
            chooseLocation.setAllCaps(false);
            chooseLocation.setText(ui("Choose profile"));
            chooseLocation.setContentDescription(ui("Choose profile"));
            chooseLocation.setOnClickListener(v -> chooseLocationFromHome());
            homeChooseProfileTarget = chooseLocation;
            reconnectButton = new ImageButton(this);
            reconnectButton.setOnClickListener(v -> {
                MBoxVpnService.State state = MBoxVpnService.getState();
                if (guideVisible || MBoxVpnService.paused() || !ProfileActions.canReconnect(state)) return;
                reconnectEnabledAt = android.os.SystemClock.uptimeMillis() + 1000;
                v.setEnabled(false);
                v.postDelayed(this::refreshUi, 1000);
                try { startService(new Intent(this, MBoxVpnService.class).setAction(MBoxVpnService.ACTION_RECONNECT)); }
                catch (RuntimeException unavailable) { uiMessage = "Could not start VPN service"; refreshUi(); }
            });
            animatePress(reconnectButton);
            ProfileActions.add(this, panel, chooseLocation, reconnectButton);
            ProfileActions.configureStatus(this, status);
            panel.addView(status);
            LinearLayout.LayoutParams panelParams = new LinearLayout.LayoutParams(-1, -2);
            panelParams.topMargin = dp(42);
            panelParams.bottomMargin = dp(26);
            root.addView(panel, panelParams);

            GradientDrawable primaryBackground = new GradientDrawable();
            primaryBackground.setColor(getColor(R.color.mbox_primary_bg));
            primaryBackground.setCornerRadius(dp(18));
            connectButton.setBackground(primaryBackground);
            connectButton.setBackgroundTintList(null);
            connectButton.setTextColor(getColor(R.color.mbox_on_primary_bg));
            connectButton.setAllCaps(false);
            connectButton.setTextSize(17);
            connectButton.setTypeface(null, Typeface.BOLD);

            GradientDrawable stopBackground = new GradientDrawable();
            stopBackground.setColor(getColor(R.color.mbox_stop_bg));
            stopBackground.setCornerRadius(dp(18));
            disconnectButton.setBackground(stopBackground);
            disconnectButton.setBackgroundTintList(null);
            disconnectButton.setTextColor(getColor(R.color.mbox_on_stop_bg));
            disconnectButton.setAllCaps(false);
            disconnectButton.setTextSize(17);
            ProfileActions.addButtons(this, root, connectButton, disconnectButton);
            animatePress(connectButton);
            animatePress(disconnectButton);
            animatePress(chooseLocation);

            Button traffic = guideActionButton(UiLanguage.text(this, "Traffic statistics", "Статистика трафика"), false);
            traffic.setOnClickListener(v -> TrafficPage.show(this));
            homeTrafficTarget = traffic;
            animatePress(traffic);
            LinearLayout.LayoutParams trafficLayout = new LinearLayout.LayoutParams(-1, dp(52));
            trafficLayout.topMargin = dp(12);
            root.addView(traffic, trafficLayout);
            Button profiles = new Button(this);
            profiles.setText(ui("Profiles"));
            profiles.setOnClickListener(v -> showProfileHub());
            homeProfilesTarget = profiles;
            Button settings = new Button(this);
            settings.setText(ui("Settings"));
            settings.setOnClickListener(v -> showSettingsHome());
            homeSettingsTarget = settings;
            LinearLayout navigation = new LinearLayout(this);
            navigation.setOrientation(LinearLayout.HORIZONTAL);
            for (Button secondary : new Button[]{updateProfileButton, profiles, settings}) {
                secondary.setAllCaps(false);
                secondary.setTextSize(15);
                secondary.setTextColor(getColor(R.color.mbox_text));
                GradientDrawable background = new GradientDrawable();
                background.setColor(getColor(R.color.mbox_surface));
                background.setCornerRadius(dp(16));
                background.setStroke(dp(1), getColor(R.color.mbox_border));
                secondary.setBackground(background);
                secondary.setBackgroundTintList(null);
                animatePress(secondary);
                if (secondary == updateProfileButton) {
                    LinearLayout.LayoutParams layout = new LinearLayout.LayoutParams(-1, dp(54));
                    layout.topMargin = dp(12);
                    root.addView(secondary, layout);
                } else {
                    LinearLayout.LayoutParams layout = new LinearLayout.LayoutParams(0, -1, 1f);
                    if (secondary == profiles) layout.rightMargin = dp(6);
                    else layout.leftMargin = dp(6);
                    navigation.addView(secondary, layout);
                }
            }
            LinearLayout.LayoutParams navLayout = new LinearLayout.LayoutParams(-1, dp(54));
            navLayout.topMargin = dp(12);
            root.addView(navigation, navLayout);

            View footerSpace = new View(this);
            root.addView(footerSpace, new LinearLayout.LayoutParams(1, 0, 1f));
            LinearLayout communityLinks = new LinearLayout(this);
            communityLinks.setOrientation(LinearLayout.HORIZONTAL);
            TextView releases = communityLink("GitHub · Releases", "GitHub · Releases");
            releases.setOnClickListener(v -> openGithubReleases());
            communityLinks.addView(releases, new LinearLayout.LayoutParams(0, dp(48), 1f));
            TextView telegram = communityLink("Telegram · Community", "Telegram community");
            telegram.setOnClickListener(v -> openExternalPage("https://t.me/github_mailbox"));
            communityLinks.addView(telegram, new LinearLayout.LayoutParams(0, dp(48), 1f));
            root.addView(communityLinks, new LinearLayout.LayoutParams(-1, dp(48)));
            UpdatePanel.addVersionFooter(this, root);
        } else {
            root.addView(title);
            root.addView(profile);
            root.addView(subscriptionStatus);
            root.addView(status);
            root.addView(connectButton);
            root.addView(disconnectButton);
            root.addView(clipboardButton);
            root.addView(manualLabel);
            root.addView(link);
            root.addView(importButton);
        }
        scroll.addView(root);
        showScrollPage(scroll);
        refreshUi();
    }

    // MBOX_BETA43_NATIVE_SCREENS: no second Activity and no new privileged service.
    LinearLayout openPage(String heading, String subtitle, Page page) {
        currentPage = page;
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(getColor(R.color.mbox_bg));
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(22), dp(18), dp(22), dp(30));

        TextView back = new TextView(this);
        back.setText(ui("‹  Back"));
        back.setContentDescription(ui("Back to MBox"));
        back.setTextSize(16);
        back.setTextColor(getColor(R.color.mbox_accent));
        back.setPadding(0, dp(8), 0, dp(24));
        back.setOnClickListener(v -> navigateBack());
        content.addView(back);

        TextView titleView = new TextView(this);
        titleView.setText(ui(heading));
        titleView.setTextSize(30);
        titleView.setTypeface(null, Typeface.BOLD);
        titleView.setTextColor(getColor(R.color.mbox_text));
        content.addView(titleView);

        TextView lead = new TextView(this);
        lead.setText(ui(subtitle));
        lead.setTextSize(14);
        lead.setTextColor(getColor(R.color.mbox_muted));
        lead.setPadding(0, dp(10), 0, dp(26));
        content.addView(lead);
        scroll.addView(content);
        showScrollPage(scroll);
        return content;
    }

    // Target SDK 36 enforces edge-to-edge on Android 15+. Keep safe-area
    // padding separate from the page's visual padding; never accumulate it.
    private void showScrollPage(ScrollView scroll) {
        if (Build.VERSION.SDK_INT >= 35) {
            scroll.setOnApplyWindowInsetsListener((view, insets) -> {
                android.graphics.Insets safe = insets.getInsets(
                        android.view.WindowInsets.Type.systemBars()
                                | android.view.WindowInsets.Type.displayCutout()
                                | android.view.WindowInsets.Type.ime());
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
                return insets;
            });
        }
        setContentView(scroll);
        if (Build.VERSION.SDK_INT >= 35) scroll.requestApplyInsets();
    }

    private void showFullPage(View page) {
        if (Build.VERSION.SDK_INT >= 35) {
            page.setOnApplyWindowInsetsListener((view, insets) -> {
                android.graphics.Insets safe = insets.getInsets(
                        android.view.WindowInsets.Type.systemBars()
                                | android.view.WindowInsets.Type.displayCutout()
                                | android.view.WindowInsets.Type.ime());
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
                return insets;
            });
        }
        setContentView(page);
        if (Build.VERSION.SDK_INT >= 35) page.requestApplyInsets();
    }

    static void animatePress(View view) {
        android.animation.StateListAnimator states = new android.animation.StateListAnimator();
        for (boolean pressed : new boolean[]{true, false}) {
            float scale = pressed ? 0.96f : 1f;
            android.animation.ObjectAnimator animation = android.animation.ObjectAnimator.ofPropertyValuesHolder(view,
                    android.animation.PropertyValuesHolder.ofFloat("scaleX", scale),
                    android.animation.PropertyValuesHolder.ofFloat("scaleY", scale));
            animation.setDuration(120);
            states.addState(pressed ? new int[]{android.R.attr.state_enabled, android.R.attr.state_pressed}
                    : new int[0], animation);
        }
        view.setStateListAnimator(states);
    }

    LinearLayout addPageAction(LinearLayout content, String title, String subtitle,
                               Runnable action) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(18), dp(16), dp(18), dp(16));
        GradientDrawable background = new GradientDrawable();
        background.setColor(getColor(R.color.mbox_surface));
        background.setCornerRadius(dp(17));
        background.setStroke(dp(1), getColor(R.color.mbox_border));
        card.setBackground(background);
        card.setClickable(true);
        card.setFocusable(true);
        card.setOnClickListener(v -> action.run());
        animatePress(card);
        TextView name = new TextView(this);
        String label = ui(title.replace("  ✓", "")) + (title.endsWith("  ✓") ? "  ✓" : "") + "  ›";
        name.setText(pickerLabel(label));
        name.setTypeface(null, Typeface.BOLD);
        name.setTextColor(getColor(R.color.mbox_text));
        name.setTextSize(16);
        card.addView(name);
        if (!subtitle.isEmpty()) {
            TextView description = new TextView(this);
            description.setText(ui(subtitle));
            description.setTextSize(13);
            description.setTextColor(getColor(R.color.mbox_muted));
            description.setPadding(0, dp(7), 0, 0);
            card.addView(description);
        }
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.bottomMargin = dp(12);
        content.addView(card, lp);
        return card;
    }

    private void navigateBack() {
        if (currentPage == Page.NOTIFICATION_HELP) {
            NotificationSettings.show(this);
        } else if (currentPage == Page.NOTIFICATIONS) {
            if (guideVisible) renderGuide(); else showSettingsHome();
        } else if (currentPage == Page.HOME) {
            if (Build.VERSION.SDK_INT < 33) super.onBackPressed();
            else if (!isTaskRoot() || !moveTaskToBack(true)) finishAfterTransition();
        } else if (currentPage == Page.PROFILE_PICKER) {
            cancelProfilePickerMeasurement();
            if (pickerReturnPage == Page.PROFILES) showProfileHub(); else buildUi();
        } else if (currentPage == Page.DELETE_PROFILE || currentPage == Page.SUBSCRIPTIONS) {
            showProfileHub();
        } else if (currentPage == Page.LANGUAGE || currentPage == Page.ADVANCED) {
            showSettingsHome();
        } else {
            buildUi();
        }
    }

    // Android 10–12 dispatch Back here. API 33+ registers handleBack in onCreate.
    @Override
    @android.annotation.SuppressLint("GestureBackNavigation")
    @SuppressWarnings("deprecation")
    public void onBackPressed() { handleBack(); }

    private void handleBack() {
        if (guideVisible && guideOverlay != null && guideOverlay.getParent() != null) { guideBack(); return; }
        if (guideVisible && currentPage != Page.NOTIFICATIONS && currentPage != Page.NOTIFICATION_HELP) { guideBack(); return; }
        navigateBack();
    }

    private void openGithubReleases() { openExternalPage(ReleaseUpdates.releasesUrl()); }

    private TextView communityLink(String label, String description) {
        TextView link = new TextView(this);
        link.setText(ui(label)); link.setContentDescription(ui(description));
        link.setTextSize(13); link.setTextColor(getColor(R.color.mbox_muted));
        link.setGravity(Gravity.CENTER); link.setPadding(dp(3), dp(8), dp(3), dp(8));
        return link;
    }

    private void openExternalPage(String url) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW,
                    Uri.parse(url)));
        } catch (android.content.ActivityNotFoundException error) {
            uiMessage = ui("No browser available");
            refreshUi();
        }
    }

    private void updateActiveProfile() {
        if (subscriptionConnecting) return;
        if (MBoxVpnService.getState() != MBoxVpnService.State.STOPPED) {
            MBoxEventLog.event(this,"SUB_BLOCKED_VPN");
            new AlertDialog.Builder(this, R.style.MBoxDialog)
                    .setMessage(ui("Disconnect VPN before changing profiles"))
                    .setPositiveButton(ui("OK"), null).show();
            return;
        }
        String id = SubscriptionStore.activeId(this);
        if (id.isEmpty()) showImportDialog();
        else refreshOneSubscription(id);
    }

    private void showSettingsHome() {
        LinearLayout content = openPage("Settings", "Everything you need, in one place.",
                Page.SETTINGS);
        settingsTransportTarget = addPageAction(content, UiLanguage.text(this, "Transport", "Транспорт"),
                TransportSettings.summary(this), () -> TransportSettings.show(this, this::showSettingsHome));
        addPageAction(content,
                UiLanguage.text(this, "Connection maintenance", "Поддержание соединения"),
                StabilitySettings.description(this), () -> StabilitySettings.choose(this, this::showSettingsHome));
        settingsNotificationsTarget = addPageAction(content, UiLanguage.text(this, "Notifications", "Уведомления"), UiLanguage.text(this, "Permissions, channels and banner test", "Разрешения, каналы и проверка баннеров"), () -> NotificationSettings.show(this));
        UpdatePanel.addBetaToggle(this, content);
        android.widget.Switch direct = UpdatePanel.addSwitchCard(this, content,
                UiLanguage.text(this, "Subscriptions", "Подписки"),
                UiLanguage.text(this, "Refresh without VPN", "Обновлять без VPN"),
                UiLanguage.text(this,
                        "When you open MBox with the VPN off, the active subscription refreshes directly using system DNS.",
                        "При открытии MBox с выключенным VPN активная подписка обновляется напрямую через системный DNS."));
        android.content.SharedPreferences prefs = getSharedPreferences("mbox-stability", MODE_PRIVATE);
        direct.setChecked(prefs.getBoolean("refresh_offline", false));
        direct.setOnCheckedChangeListener((v, value) -> prefs.edit().putBoolean("refresh_offline", value).apply());
        addPageAction(content, "Language", "Use device language or choose manually",
                this::showLanguagePage);
        addPageAction(content, "Bug reporting", "Report a problem and attach an event log",
                this::showAdvancedSettings);
        addPageAction(content, UiLanguage.text(this, "Getting started", "Знакомство с интерфейсом"),
                UiLanguage.text(this, "Explore the MBox screens", "Познакомиться с экранами MBox"), () -> showGuide());
        // Profile operations have their own entry point on Home.
    }

    private void showAdvancedSettings() {
        LinearLayout content = openPage("Bug reporting", "Report a problem and attach an event log", Page.ADVANCED);
        addPageAction(content, "Export event logs", "Save a local event journal for support",
                this::exportEventLogs);
        addPageAction(content, ui("Clear event logs"), ui("Delete locally stored event logs?"), () ->
                new AlertDialog.Builder(this, R.style.MBoxDialog).setTitle(ui("Clear event logs"))
                        .setMessage(ui("Delete locally stored event logs?")).setNegativeButton(ui("Cancel"), null)
                        .setPositiveButton(ui("Clear"), (d, w) -> MBoxEventLog.clear(this, handler,
                                () -> eventExportMessage(ui("Event logs cleared")))).show());
        TextView instructions = new TextView(this);
        instructions.setText(UiLanguage.text(this,
                "How to report a bug:\n" +
                        "1. Export the event log as soon as possible after the failure.\n" +
                        "2. Describe what happened and how to reproduce it. Include the MBox version, phone model, Android version and approximate time.\n" +
                        "3. Review the file and attach it to a GitHub issue or a message in the appropriate Telegram topic (links on the home screen). Never share secret profiles, tokens or keys.\n" +
                        "The journal is local; sharing is manual.",
                "Как сообщить об ошибке:\n" +
                        "1. Экспортируйте журнал событий как можно скорее после сбоя.\n" +
                        "2. Опишите, что произошло и как повторить проблему. Укажите версию MBox, модель телефона, версию Android и примерное время сбоя.\n" +
                        "3. Проверьте файл и приложите его к GitHub Issues или сообщению в соответствующей теме Telegram (ссылки на главном экране). Не отправляйте секретные профили, токены и ключи.\n" +
                        "Журнал хранится локально; отправка только вручную."));
        instructions.setTextSize(14);
        instructions.setTextColor(getColor(R.color.mbox_muted));
        instructions.setLineSpacing(dp(5), 1f);
        instructions.setPadding(dp(4), dp(8), dp(4), dp(12));
        content.addView(instructions);
    }

    void exportEventLogs() {
        new AlertDialog.Builder(this, R.style.MBoxDialog).setTitle(ui("Export event logs"))
                .setMessage(UiLanguage.text(this, "Include device and connection status in a local TXT report?",
                        "Сохранить журнал со сведениями об устройстве и подключении в TXT?"))
                .setNegativeButton(ui("Cancel"), null).setPositiveButton(UiLanguage.text(this, "Save", "Сохранить"), (d,w) -> saveJournal()).show();
    }

    private void saveJournal() {
        Intent document = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        document.addCategory(Intent.CATEGORY_OPENABLE);
        document.setType("text/plain");
        document.putExtra(Intent.EXTRA_TITLE, "MBox-events-" +
                java.time.LocalDate.now(java.time.ZoneOffset.UTC) + ".txt");
        try { startActivityForResult(document, EVENT_LOG_EXPORT_REQUEST); }
        catch (android.content.ActivityNotFoundException error) {
            eventExportMessage("Document picker unavailable");
        }
    }

    private void eventExportMessage(String message) {
        if (!isFinishing() && !isDestroyed())
            android.widget.Toast.makeText(this, ui(message), android.widget.Toast.LENGTH_SHORT).show();
    }

    // MBOX_BETA5_SIMPLE_PROFILE_HUB: three everyday actions; maintenance is secondary.
    private void showProfileHub() {
        profileSubscriptionsTarget = profileLocationTarget = profileClipboardTarget = profileAddTarget = null;
        LinearLayout content = openPage("Profiles & subscriptions",
                "Choose a connection or add a new one.", Page.PROFILES);
        TextView active = new TextView(this);
        active.setText(ui("CURRENT CONNECTION") + "\n" + (ProfileStore.hasProfile(this)
                ? ProfileStore.profileName(this) : ui("No profile imported")));
        active.setTextSize(18);
        active.setTypeface(null, Typeface.BOLD);
        active.setTextColor(getColor(R.color.mbox_text));
        active.setPadding(dp(18), dp(18), dp(18), dp(18));
        GradientDrawable background = new GradientDrawable();
        background.setColor(getColor(R.color.mbox_surface));
        background.setCornerRadius(dp(18));
        background.setStroke(dp(1), getColor(R.color.mbox_border));
        active.setBackground(background);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.bottomMargin = dp(18);
        content.addView(active, params);

        profileLocationTarget = addPageAction(content, "Change location", "Choose a saved location, even while connected",
                this::chooseLocationFromHome);
        profileClipboardTarget = addPageAction(content, "Import from clipboard", "Read a link from your clipboard",
                this::importFromClipboard);
        profileAddTarget = addPageAction(content, "Add connection", "Paste a profile link or subscription URL",
                this::showImportDialog);
        if (getPackageName().equals("io.mbox.android.lab")) {
            addPageAction(content,
                    UiLanguage.text(this, "Import .mbox file (Lab)", "Импорт .mbox-файла (Lab)"),
                    UiLanguage.text(this, "Choose a local test profile", "Выбрать локальный тестовый профиль"),
                    this::pickLabProfileFile);
        }
        TextView subscriptionsHeading = new TextView(this);
        subscriptionsHeading.setText(ui("My subscriptions"));
        subscriptionsHeading.setTextColor(getColor(R.color.mbox_muted));
        subscriptionsHeading.setTextSize(14);
        subscriptionsHeading.setPadding(0, dp(8), 0, dp(12));
        content.addView(subscriptionsHeading);
        try {
            java.util.List<String> ids = SubscriptionStore.ids(this);
            for (String id : ids) {
                LinearLayout subscription = addPageAction(content, SubscriptionStore.subscriptionLabel(this, id),
                        "Choose location, update or remove", () -> showSubscriptionActions(id));
                if (profileSubscriptionsTarget == null) profileSubscriptionsTarget = subscription;
            }
            if (ids.isEmpty()) {
                TextView empty = new TextView(this);
                empty.setText(ui("No subscriptions saved yet."));
                empty.setTextColor(getColor(R.color.mbox_muted));
                empty.setPadding(0, 0, 0, dp(12));
                content.addView(empty);
                profileSubscriptionsTarget = subscriptionsHeading;
            }
        } catch (Exception error) {
            if (profileSubscriptionsTarget == null) profileSubscriptionsTarget = subscriptionsHeading;
            showImportError(new Exception("Cannot read saved subscriptions"));
        }

        addPageAction(content, "More options", "Update all or manage a saved direct profile",
                this::showProfileExtras);
    }
    // MBOX_BETA5_PROFILE_HUB_CATALOG_FIX: keep the direct-profile collection reachable.
    private void showProfileExtras() {
        java.util.List<String> labels = new java.util.ArrayList<>();
        java.util.List<Integer> choices = new java.util.ArrayList<>();
        Runnable openSavedProfiles = this::showDirectProfiles;
        if (SubscriptionStore.isConfigured(this)) { labels.add(ui("Update all subscriptions")); choices.add(0); }
        if (SubscriptionStore.hasDirect(this)) { labels.add(ui("Use saved direct profile")); choices.add(1); }
        if (SubscriptionStore.hasDirect(this) ||
                (SubscriptionStore.activeId(this).isEmpty() && ProfileStore.hasProfile(this))) {
            labels.add(ui("Delete saved direct profile")); choices.add(2);
        }
        labels.add(ui("Saved profiles")); choices.add(3);
        new AlertDialog.Builder(this, R.style.MBoxDialog).setTitle(ui("More options"))
                .setItems(labels.toArray(new String[0]), (d, which) -> {
                    if (!vpnStopped()) {
                        if (choices.get(which) != 3) { showStopVpnForEditing(); return; }
                    }
                    switch (choices.get(which)) {
                        case 0: refreshSubscription(true); break;
                        case 1:
                            try { SubscriptionStore.activateDirect(this); showProfileHub(); }
                            catch (Exception error) { showImportError(error); }
                            break;
                        case 2: showDeleteDirectProfile(); break;
                        case 3: openSavedProfiles.run(); break;
                        default: break;
                    }
                }).setNegativeButton(ui("Cancel"), null).show();
    }
    private void showStopVpnForEditing() {
        new AlertDialog.Builder(this, R.style.MBoxDialog)
                .setMessage(ui("Disconnect VPN to edit saved subscriptions or delete profiles."))
                .setPositiveButton(ui("OK"), null).show();
    }

    private void showLanguagePage() {
        LinearLayout content = openPage("Language selection",
                "The app follows your device language unless you choose otherwise.", Page.LANGUAGE);
        String selected = UiLanguage.selection(this);
        addPageAction(content, "System default" + ("system".equals(selected) ? "  ✓" : ""),
                "Follow device language", () -> selectLanguage("system"));
        addPageAction(content, "Russian" + ("ru".equals(selected) ? "  ✓" : ""),
                "Use Russian", () -> selectLanguage("ru"));
        addPageAction(content, "English" + ("en".equals(selected) ? "  ✓" : ""),
                "Use English", () -> selectLanguage("en"));
    }

    private void selectLanguage(String code) {
        if (!UiLanguage.set(this, code)) {
            uiMessage = "Failed to save language preference";
        } else {
            MBoxVpnService.refreshNotificationLanguage();
        }
        showSettingsHome(); // Redraw only the UI. Do not restart the tunnel.
    }

    private void showDeleteDirectProfile() {
        if (!vpnStopped()) return;
        LinearLayout content = openPage("Delete profile",
                "Remove this profile from this device only. Server credentials remain valid until revoked by an administrator.",
                Page.DELETE_PROFILE);
        android.widget.CheckBox confirm = new android.widget.CheckBox(this);
        confirm.setText(ui("I understand this removes local profile data"));
        confirm.setTextColor(getColor(R.color.mbox_text));
        confirm.setButtonTintList(android.content.res.ColorStateList.valueOf(getColor(R.color.mbox_accent)));
        confirm.setPadding(0, dp(14), 0, dp(22));
        content.addView(confirm);
        Button delete = new Button(this);
        delete.setText(ui("Delete local profile"));
        delete.setTextColor(getColor(R.color.mbox_on_danger));
        delete.setAllCaps(false);
        GradientDrawable danger = new GradientDrawable();
        danger.setColor(getColor(R.color.mbox_danger));
        danger.setCornerRadius(dp(16));
        delete.setBackground(danger);
        delete.setEnabled(false);
        confirm.setOnCheckedChangeListener((v, checked) -> delete.setEnabled(checked));
        delete.setOnClickListener(v -> {
            if (!confirm.isChecked() || !vpnStopped()) return;
            try {
                boolean activeDirect = SubscriptionStore.activeId(this).isEmpty();
                // If a subscription is active, remove only direct credentials.
                DirectProfiles.deleteActive(this);
                SubscriptionStore.deleteSavedDirect(this);
                if (activeDirect) ProfileStore.deleteActiveProfile(this);
                uiMessage = ui("Profile removed");
                showProfileHub();
            } catch (Exception error) { showImportError(error); }
        });
        content.addView(delete, new LinearLayout.LayoutParams(-1, dp(56)));
    }


    private void showSubscriptionDialog() {
        EditText input = new EditText(this);
        input.setHint(ui("https://your-server.example/api/v2/…"));
        input.setSingleLine(false);
        new AlertDialog.Builder(this, R.style.MBoxDialog).setTitle(ui("Add MBox subscription"))
                .setView(input).setNegativeButton(ui("Cancel"), null)
                .setPositiveButton(ui("Import"), (d,w) -> importSubscription(input.getText().toString().trim()))
                .show();
    }

    private boolean vpnStopped() {
        if (subscriptionConnecting) {uiMessage="Subscription update in progress";refreshUi();return false;}
        if (MBoxVpnService.getState() == MBoxVpnService.State.STOPPED) return true;
        uiMessage = "Disconnect VPN before changing profiles";
        refreshUi();
        return false;
    }
    private void importSubscription(String url) {
        if (!vpnStopped()) {
            MBoxEventLog.event(this, subscriptionConnecting ? "SUB_BLOCKED_BUSY" : "SUB_BLOCKED_VPN");
            if (!subscriptionConnecting) showStopVpnForEditing();
            return;
        }
        subscriptionConnecting = true;
        new Thread(() -> {
            try {
                String id = SubscriptionStore.importUrl(this, url);
                checkSubscriptionStopped();
                // Do not erase direct profiles or other subscriptions.
                SubscriptionStore.activate(this, id);
                handler.post(() -> {
                    subscriptionConnecting = false;
                    uiMessage = "Subscription saved";
                    refreshUi();
                    showSubscriptionEndpoints(id);
                });
            } catch (Exception ex) {
                handler.post(() -> { subscriptionConnecting = false; showImportError(ex); });
            }
        }, "MBox-subscribe").start();
    }
    private void showSubscriptions() {
        LinearLayout content = openPage("Subscriptions",
                "Tap a subscription to choose a location or update it.", Page.SUBSCRIPTIONS);
        try {
            final java.util.List<String> ids = SubscriptionStore.ids(this);
            final String[] labels = SubscriptionStore.subscriptionLabels(this);
            // MBOX_BETA5_SUBSCRIPTION_BRANDING_V1: local imports are not server subscriptions.
            addPageAction(content, "Local profiles", "Imported links saved on this device (no automatic updates)",
                    this::showDirectProfiles);
            if (ids.isEmpty()) {
                addPageAction(content, "Add subscription", "No subscriptions saved yet.",
                        this::showSubscriptionDialog);
                return;
            }
            for (int i = 0; i < ids.size(); i++) {
                final String id = ids.get(i);
                String title = labels[i] + (id.equals(SubscriptionStore.activeId(this)) ? "  ✓" : "");
                addPageAction(content, title, "Choose location, update or remove",
                        () -> showSubscriptionActions(id));
            }
            addPageAction(content, "Add subscription", "Paste an HTTPS subscription URL",
                    this::showSubscriptionDialog);
            addPageAction(content, "Update all subscriptions", "Get the latest available locations",
                    () -> { if (vpnStopped()) refreshSubscription(true); else showStopVpnForEditing(); });
        } catch (Exception error) { showImportError(error); }
    }
    private void showSubscriptionActions(String id) {
        final String[] choices = {ui("Choose location"), ui("Use subscription"),
                ui("Refresh subscription"), UiLanguage.text(this,"Remove from device","Удалить с устройства")};
        String title;
        try { title = SubscriptionStore.subscriptionLabel(this,id); }
        catch (Exception ignored) { title = ui("Subscription"); }
        new AlertDialog.Builder(this, R.style.MBoxDialog).setTitle(pickerLabel(title))
                .setItems(choices, (dialog, which) -> {
                    switch (which) {
                        case 0: showSubscriptionEndpoints(id); break;
                        case 1:
                            if (!vpnStopped()) { showStopVpnForEditing(); return; }
                            try { SubscriptionStore.activate(this, id); MBoxEventLog.event(this, "USER_PROFILE_SELECTED"); uiMessage = "Subscription selected"; refreshUi(); showProfileHub(); }
                            catch (Exception error) { showImportError(error); }
                            break;
                        case 2:
                            if (vpnStopped()) refreshOneSubscription(id); else showStopVpnForEditing();
                            break;
                        case 3:
                            if (!vpnStopped()) { showStopVpnForEditing(); return; }
                            new AlertDialog.Builder(this, R.style.MBoxDialog)
                                    .setTitle(ui("Remove subscription?"))
                                    .setMessage(UiLanguage.text(this,"Remove this subscription and its profiles from this device? If it is active, the current profile will also be cleared. The server link remains valid.","Удалить подписку и её профили с этого устройства? Если она активна, текущий профиль также будет очищен. Ссылка на сервере останется действительной."))
                                    .setNegativeButton(ui("Cancel"), null)
                                    .setPositiveButton(ui("Remove"), (d, w) -> {
                                        try { SubscriptionStore.remove(this, id); uiMessage = "Subscription removed"; showProfileHub(); }
                                        catch (Exception error) { showImportError(error); }
                                    }).show();
                            break;
                        default: break;
                    }
                }).setNegativeButton(ui("Close"), null).show();
    }
    // Local imports are a virtual offline subscription in the same picker.
    private void chooseLocationFromHome() { chooseProfiles(false); }
    private void showDirectProfiles() { chooseProfiles(true); }
    private void chooseProfiles(boolean localOnly) { chooseProfiles(localOnly, null); }

    private void chooseProfiles(boolean localOnly, String focusSubscription) {
        final Page originPage = currentPage;
        final Page returnTo = originPage == Page.PROFILES ? Page.PROFILES
                : originPage == Page.PROFILE_PICKER ? pickerReturnPage : Page.HOME;
        new Thread(() -> {
            try {
                java.util.List<String> groups = new java.util.ArrayList<>();
                java.util.List<String> groupIds = new java.util.ArrayList<>();
                java.util.List<java.util.List<String>> labels = new java.util.ArrayList<>();
                java.util.List<java.util.List<Runnable>> selections = new java.util.ArrayList<>();
                java.util.List<DirectProfiles.Entry> localEntries = DirectProfiles.list(this);
                String activeSubscription = SubscriptionStore.activeId(this);
                String active = DirectProfiles.active(this);
                int expanded = -1;
                if (!localOnly) {
                    java.util.List<String> ids = SubscriptionStore.ids(this);
                    for (String id : ids) {
                        if (id.equals(focusSubscription == null ? activeSubscription : focusSubscription)) expanded = groups.size();
                        groupIds.add(id);
                        groups.add(SubscriptionStore.subscriptionLabel(this, id, false));
                        java.util.List<String> names = new java.util.ArrayList<>(java.util.Arrays.asList(SubscriptionStore.labels(this, id)));
                        labels.add(names);
                        java.util.List<Runnable> actions = new java.util.ArrayList<>();
                        for (int i = 0; i < names.size(); i++) {
                            final int selected = i;
                            actions.add(() -> selectSubscriptionProfile(id, selected));
                        }
                        names.add(UiLanguage.text(this, "Measure QUIC / HTTPS", "Проверить QUIC / HTTPS"));
                        actions.add(null);
                        selections.add(actions);
                    }
                }
                if (!localEntries.isEmpty()) {
                    groupIds.add(null);
                    if (activeSubscription.isEmpty() && !active.isEmpty()) expanded = groups.size();
                    groups.add(ui("Local profiles"));
                    java.util.List<String> names = new java.util.ArrayList<>();
                    java.util.List<Runnable> actions = new java.util.ArrayList<>();
                    for (DirectProfiles.Entry item : localEntries) {
                        names.add((activeSubscription.isEmpty() && item.id.equals(active)
                                ? ProfilePickerLabels.SELECTED : "") + ProfileFlag.label(item.name));
                        actions.add(() -> selectDirectProfile(item.id));
                    }
                    labels.add(names);
                    selections.add(actions);
                }
                final int selectedGroup = expanded;
                handler.post(() -> {
                    if (isFinishing() || isDestroyed() || currentPage != originPage) return;
                    if (groups.isEmpty()) { showImportDialog(); return; }
                    showProfilePickerPage(groups, groupIds, labels, selections, selectedGroup, returnTo);
                });
            } catch (Exception error) {
                handler.post(() -> showImportError(new Exception("Cannot read saved profiles")));
            }
        }, "MBox-profile-list").start();
    }

    // Real picker layout, inert examples: the guide must not select or probe a profile.
    private void showGuidePicker(boolean measured) {
        String sample = UiLanguage.text(this, "Example subscription", "Учебная подписка");
        String first = ProfilePickerLabels.SELECTED + UiLanguage.text(this, "Location A", "Локация A");
        String second = UiLanguage.text(this, "Location B", "Локация B");
        if (measured) {
            first += "\n" + UiLanguage.text(this, "Example", "Пример") + ": QUIC 42 ms · HTTPS 78 ms";
            second += "\n" + UiLanguage.text(this, "Example", "Пример") + ": QUIC 95 ms · HTTPS 120 ms";
        }
        java.util.List<String> rows = java.util.Arrays.asList(first, second,
                UiLanguage.text(this, "Measure QUIC / HTTPS", "Проверить QUIC / HTTPS"));
        Runnable inert = () -> {};
        showProfilePickerPage(java.util.Collections.singletonList(sample), java.util.Collections.singletonList(null),
                java.util.Collections.singletonList(rows),
                java.util.Collections.singletonList(java.util.Arrays.asList(inert, inert, inert)), 0, Page.HOME);
    }

    private void showProfilePickerPage(java.util.List<String> groups, java.util.List<String> groupIds,
                                       java.util.List<java.util.List<String>> labels,
                                       java.util.List<java.util.List<Runnable>> selections,
                                       int selectedGroup, Page returnTo) {
        cancelProfilePickerMeasurement();
        pickerReturnPage = returnTo;
        currentPage = Page.PROFILE_PICKER;

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(getColor(R.color.mbox_bg));

        LinearLayout header = new LinearLayout(this);
        header.setOrientation(LinearLayout.VERTICAL);
        header.setPadding(dp(22), dp(18), dp(22), dp(12));
        TextView back = new TextView(this);
        back.setText(ui("‹  Back"));
        back.setTextSize(16);
        back.setTextColor(getColor(R.color.mbox_accent));
        back.setPadding(0, dp(8), 0, dp(22));
        back.setOnClickListener(v -> { if (guideVisible) guideBack(); else navigateBack(); });
        header.addView(back);
        TextView heading = new TextView(this);
        heading.setText(ui("Choose profile"));
        heading.setTextSize(30);
        heading.setTypeface(null, Typeface.BOLD);
        heading.setTextColor(getColor(R.color.mbox_text));
        header.addView(heading);
        TextView subtitle = new TextView(this);
        subtitle.setText(ui("Expand a subscription to select a location or measure its QUIC / HTTPS response time."));
        subtitle.setTextSize(14);
        subtitle.setTextColor(getColor(R.color.mbox_muted));
        subtitle.setPadding(0, dp(10), 0, dp(12));
        header.addView(subtitle);
        root.addView(header, new LinearLayout.LayoutParams(-1, -2));

        java.util.Map<Integer, java.util.Map<Integer, String>> latency = new java.util.HashMap<>();
        java.util.Map<Integer, String> measureStatus = new java.util.HashMap<>();
        android.widget.ExpandableListView list = new android.widget.ExpandableListView(this);
        profilePickerList = list;
        list.setGroupIndicator(null);
        list.setBackgroundColor(getColor(R.color.mbox_bg));
        list.setDividerHeight(dp(6));
        list.setDivider(new android.graphics.drawable.ColorDrawable(Color.TRANSPARENT));
        list.setSelector(android.R.color.transparent);
        list.setPadding(dp(18), dp(2), dp(18), dp(8));
        list.setClipToPadding(false);
        android.widget.BaseExpandableListAdapter adapter = new android.widget.BaseExpandableListAdapter() {
            @Override public int getGroupCount() { return groups.size(); }
            @Override public int getChildrenCount(int group) { return labels.get(group).size(); }
            @Override public Object getGroup(int group) { return groups.get(group); }
            @Override public Object getChild(int group, int child) { return labels.get(group).get(child); }
            @Override public long getGroupId(int group) { return group; }
            @Override public long getChildId(int group, int child) { return child; }
            @Override public boolean hasStableIds() { return false; }
            @Override public boolean isChildSelectable(int group, int child) { return true; }

            private TextView row(CharSequence value, boolean group) {
                TextView text = new TextView(MainActivity.this);
                text.setText(value);
                text.setTextSize(group ? 16 : 15);
                text.setTextColor(getColor(R.color.mbox_text));
                text.setGravity(Gravity.CENTER_VERTICAL);
                text.setLineSpacing(dp(2), 1f);
                text.setPadding(dp(group ? 18 : 30), dp(group ? 16 : 13), dp(18), dp(group ? 16 : 13));
                GradientDrawable background = new GradientDrawable();
                background.setColor(getColor(group ? R.color.mbox_surface : R.color.mbox_surface_alt));
                background.setCornerRadius(dp(group ? 14 : 11));
                if (group) background.setStroke(dp(1), getColor(R.color.mbox_border));
                text.setBackground(background);
                return text;
            }

            @Override public View getGroupView(int group, boolean expanded, View old, android.view.ViewGroup parent) {
                String title = groups.get(group) + (expanded ? "  ▾" : "  ›");
                return row(pickerLabel(title), true);
            }

            @Override public View getChildView(int group, int child, boolean last, View old, android.view.ViewGroup parent) {
                String name = labels.get(group).get(child);
                boolean measureAction = selections.get(group).get(child) == null;
                String detail = measureAction ? measureStatus.get(group)
                        : latency.getOrDefault(group, java.util.Collections.emptyMap()).get(child);
                CharSequence styled = pickerLabel(name);
                if (detail != null && !detail.isEmpty()) {
                    android.text.SpannableStringBuilder value = new android.text.SpannableStringBuilder(styled);
                    value.append("\n").append(detail);
                    styled = value;
                }
                return row(styled, false);
            }
        };
        list.setAdapter(adapter);
        root.addView(list, new LinearLayout.LayoutParams(-1, 0, 1f));

        Button importButton = new Button(this);
        importButton.setText(ui("Import another profile"));
        importButton.setAllCaps(false);
        importButton.setTextSize(15);
        importButton.setTextColor(getColor(R.color.mbox_text));
        GradientDrawable importBackground = new GradientDrawable();
        importBackground.setColor(getColor(R.color.mbox_surface));
        importBackground.setCornerRadius(dp(15));
        importBackground.setStroke(dp(1), getColor(R.color.mbox_border));
        importButton.setBackground(importBackground);
        importButton.setBackgroundTintList(null);
        LinearLayout.LayoutParams importParams = new LinearLayout.LayoutParams(-1, dp(52));
        importParams.setMargins(dp(22), dp(8), dp(22), dp(18));
        root.addView(importButton, importParams);
        importButton.setOnClickListener(v -> { if (!guideVisible) showImportDialog(); });

        list.setOnChildClickListener((parent, view, group, child, rowId) -> {
            Runnable selection = selections.get(group).get(child);
            if (selection != null) {
                selection.run();
                return true;
            }
            if (profilePickerJob != null) {
                measureStatus.put(group, UiLanguage.text(this, "A check is already running", "Проверка уже выполняется"));
                adapter.notifyDataSetChanged();
                return true;
            }
            if (MBoxVpnService.updateLockdownEnabled()) {
                String id = groupIds.get(group);
                if (id.equals(SubscriptionStore.activeId(this)) && MBoxVpnService.requestActiveRtt()) {
                    measureStatus.put(group, UiLanguage.text(this,"Active connection…","Активное соединение…"));
                    handler.postDelayed(() -> {
                        if (profilePickerList != list || !id.equals(SubscriptionStore.activeId(this))) return;
                        measureStatus.put(group, MBoxVpnService.pathRtt());
                        adapter.notifyDataSetChanged();
                    }, 5250);
                } else measureStatus.put(group, UiLanguage.text(this, "Lockdown · active connection only", "Lockdown · только текущее соединение"));
                adapter.notifyDataSetChanged();
                return true;
            }
            java.util.Map<Integer, String> values = new java.util.HashMap<>();
            latency.put(group, values);
            measureStatus.put(group, UiLanguage.text(this, "Measuring…", "Измерение…"));
            for (int i = 0; i < labels.get(group).size() - 1; i++)
                values.put(i, UiLanguage.text(this, "Waiting…", "Ожидание…"));
            ProfileLatency.Job job = ProfileLatency.measure(this, groupIds.get(group), (index, result) -> {
                if (currentPage != Page.PROFILE_PICKER || profilePickerList != list || index < 0 || index >= labels.get(group).size() - 1) return;
                values.put(index, result);
                adapter.notifyDataSetChanged();
            }, message -> {
                profilePickerJob = null;
                if (currentPage != Page.PROFILE_PICKER || profilePickerList != list) return;
                for (int i = 0; i < labels.get(group).size() - 1; i++) {
                    if (UiLanguage.text(this, "Waiting…", "Ожидание…").equals(values.get(i)))
                        values.put(i, UiLanguage.text(this, "Not measured", "Не измерено"));
                }
                measureStatus.put(group, message);
                adapter.notifyDataSetChanged();
            });
            profilePickerJob = job;
            if (job == null) {
                latency.remove(group);
                measureStatus.put(group, UiLanguage.text(this, "Another check is running; retry shortly", "Выполняется другая проверка; повторите позже"));
            }
            adapter.notifyDataSetChanged();
            return true;
        });

        showFullPage(root);
        if (selectedGroup >= 0) {
            list.expandGroup(selectedGroup);
            list.post(() -> list.setSelectedGroup(selectedGroup));
        } else if (groups.size() == 1) list.expandGroup(0);
    }

    private CharSequence pickerLabel(String value) {
        return ProfilePickerLabels.color(this, new String[]{value})[0];
    }

    private void cancelProfilePickerMeasurement() {
        ProfileLatency.Job job = profilePickerJob;
        profilePickerJob = null;
        profilePickerList = null;
        if (job != null) job.cancel();
    }

    private void selectDirectProfile(String id) {
        cancelProfilePickerMeasurement();
        buildUi();
        requestProfileSelection(MBoxVpnService.ACTION_SWITCH_DIRECT, id, -1);
    }
    private void selectSubscriptionProfile(String id, int index) {
        cancelProfilePickerMeasurement();
        buildUi();
        requestProfileSelection(MBoxVpnService.ACTION_SWITCH_SUBSCRIPTION, id, index);
    }
    private void requestProfileSelection(String action, String id, int index) {
        MBoxEventLog.event(this, "USER_PROFILE_SELECTED");
        if (subscriptionConnecting) return;
        MBoxVpnService.State s = MBoxVpnService.getState();
        if (s != MBoxVpnService.State.STOPPED && s != MBoxVpnService.State.CONNECTED &&
                s != MBoxVpnService.State.RECOVERING && s != MBoxVpnService.State.FAILED) {
            uiMessage = "Connection transition in progress";
            refreshUi();
            return;
        }
        Intent intent = new Intent(this, MBoxVpnService.class).setAction(action)
                .putExtra(MBoxVpnService.EXTRA_PROFILE_ID, id)
                .putExtra(MBoxVpnService.EXTRA_PROFILE_INDEX, index);
        if (s == MBoxVpnService.State.STOPPED) {
            // Block Connect while local credential material is being changed.
            subscriptionConnecting = true;
            refreshUi();
            new Thread(() -> {
                try {
                    if (MBoxVpnService.ACTION_SWITCH_DIRECT.equals(action)) DirectProfiles.activate(this, id);
                    else SubscriptionStore.selectEndpoint(this, id, index);
                    handler.post(() -> { subscriptionConnecting = false; uiMessage = "Profile selected"; refreshUi(); });
                } catch (Exception error) {
                    handler.post(() -> { subscriptionConnecting = false; showImportError(new Exception("Profile selection failed")); });
                }
            }, "MBox-profile-select").start();
        } else {
            startService(intent);
            uiMessage = "";
            refreshUi();
        }
    }
    private void showSubscriptionEndpoints() {
        String id = SubscriptionStore.activeId(this);
        if (id.isEmpty()) {
            if (SubscriptionStore.isConfigured(this)) showSubscriptions();
            else showImportDialog();
            return;
        }
        showSubscriptionEndpoints(id);
    }
    private void showSubscriptionEndpoints(String id) {
        chooseProfiles(false, id);
    }
    private void checkSubscriptionStopped() throws SubscriptionStore.Failure {
        if (MBoxVpnService.getState() == MBoxVpnService.State.STOPPED) return;
        MBoxEventLog.event(this,"SUB_BLOCKED_VPN");
        throw new SubscriptionStore.Failure(ui("Disconnect VPN before changing profiles"));
    }
    private void refreshOneSubscription(String id) {
        if (!vpnStopped() || subscriptionConnecting) return;
        subscriptionConnecting = true;
        new Thread(() -> {
            try {
                SubscriptionStore.refreshOneForUi(this,id);
                checkSubscriptionStopped();
                if (id.equals(SubscriptionStore.activeId(this))) SubscriptionStore.applySelected(this);
                handler.post(() -> {subscriptionConnecting=false;uiMessage="Subscription updated";refreshUi();});
            } catch(Exception ex) {
                handler.post(() -> {subscriptionConnecting=false;showImportError(ex);});
            }
        }, "MBox-sub-refresh-one").start();
    }
    private void refreshSubscription(boolean notify) {
        if (!SubscriptionStore.isConfigured(this) || subscriptionConnecting || !vpnStopped()) return;
        subscriptionConnecting = true;
        new Thread(() -> {
            try {
                checkSubscriptionStopped();
                MBoxEventLog.event(this,notify ? "SUB_REFRESH_ALL" : "SUB_REFRESH_AUTO");
                if (!notify) {
                    // Keep resume fast: refresh only the ACTIVE subscription.
                    // Other subscriptions are refreshed explicitly in Settings.
                    String id = SubscriptionStore.activeId(this);
                    if (!id.isEmpty()) {
                        SubscriptionStore.refreshOneForUi(this,id);
                        checkSubscriptionStopped();
                        SubscriptionStore.applySelected(this);
                    }
                    handler.post(() -> {subscriptionConnecting=false;refreshUi();});
                } else {
                    int[] result = SubscriptionStore.refreshAll(this);
                    checkSubscriptionStopped();
                    SubscriptionStore.applySelected(this);
                    handler.post(() -> {
                        subscriptionConnecting=false;
                        uiMessage = UiLanguage.text(this, "Updated " + result[0] + ", failed " + result[1],
                                "Обновлено: " + result[0] + ", ошибок: " + result[1]);
                        refreshUi();
                    });
                }
            } catch(Exception ex) {
                handler.post(() -> {subscriptionConnecting=false;if (notify || ex instanceof SubscriptionStore.Denied) showImportError(ex);});
            }
        }, "MBox-sub-refresh").start();
    }
    private void showImportDialog() {
        EditText input = new EditText(this);
        input.setHint(ui("mbox://… or https://…/api/v2/…"));
        input.setSingleLine(false);
        input.setMinLines(2);
        input.setMaxLines(5);
        input.setInputType(InputType.TYPE_CLASS_TEXT |
                InputType.TYPE_TEXT_FLAG_MULTI_LINE |
                InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        new AlertDialog.Builder(this, R.style.MBoxDialog)
                .setTitle(ui("Import MBox profile"))
                .setView(input)
                .setNegativeButton(ui("Cancel"), null)
                .setPositiveButton(ui("Review"), (d, w) -> importLink(input.getText().toString()))
                .show();
    }
    int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private void importFromClipboard() {
        ClipboardManager clipboard = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
        if (clipboard == null || !clipboard.hasPrimaryClip()) {
            uiMessage = "Clipboard is empty";
            refreshUi();
            return;
        }
        ClipData clip = clipboard.getPrimaryClip();
        if (clip == null || clip.getItemCount() == 0) {
            uiMessage = "Clipboard is empty";
            refreshUi();
            return;
        }
        CharSequence text = clip.getItemAt(0).coerceToText(this);
        importLink(text == null ? "" : text.toString());
    }
    private void handleIntent(Intent intent) {
        if (intent == null || intent.getData() == null) {
            return;
        }
        Uri data = intent.getData();
        if ("mbox".equalsIgnoreCase(data.getScheme()) || "https".equalsIgnoreCase(data.getScheme())) {
            importLink(data.toString());
        }
    }
    /** Only the isolated Lab APK can import an operator-supplied profile file. */
    private void pickLabProfileFile() {
        if (!getPackageName().equals("io.mbox.android.lab")) return;
        Intent pick = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        pick.addCategory(Intent.CATEGORY_OPENABLE);
        // Some DocumentsProviders label .mbox as application/octet-stream.
        pick.setType("*/*");
        try {
            startActivityForResult(pick, LAB_PROFILE_FILE_REQUEST);
        } catch (android.content.ActivityNotFoundException unavailable) {
            showImportError(new Exception("No document picker installed"));
        }
    }
    private void importLink(String value) {
        if (SubscriptionStore.looksLikeSubscription(value)) { importSubscription(value);return; }
        if (value != null && value.length() <= 2048 && value.trim().regionMatches(true,0,"https://",0,8)
                && !value.contains("#") && !value.contains("?")) {
            MBoxEventLog.event(this, "SUB_LINK_INVALID");
            showImportError(new SubscriptionStore.Failure(UiLanguage.text(this,
                    "Check the HTTPS subscription link.", "Проверьте HTTPS-ссылку подписки.")));
            return;
        }
        try {
            ProfileStore.Candidate candidate = ProfileStore.parseLink(value);
            String message = ui("Profile: ") + candidate.name
                    + UiLanguage.text(this, "\nClient: ", "\nКлиент: ") + candidate.clientId
                    + UiLanguage.text(this, "\nEndpoint: ", "\nТочка входа: ") + candidate.endpoint
                    + UiLanguage.text(this, "\n\nServer key SHA-256:\n", "\n\nSHA-256 ключа сервера:\n") + candidate.serverFingerprint
                    + UiLanguage.text(this, "\n\nVerify this fingerprint over a trusted channel before replacing the active profile.",
                            "\n\nПроверьте этот отпечаток по доверенному каналу перед заменой активного профиля.")
                    + (candidate.quicUrl.isEmpty() ? "" : "\n\nQUIC: " + candidate.quicUrl
                            + UiLanguage.text(this, "\nQUIC certificate SHA-256: ", "\nSHA-256 сертификата QUIC: ") + candidate.quicCertificateFingerprint);
            Runnable commit = () -> new Thread(() -> {
                try {
                    if (MBoxVpnService.getState() != MBoxVpnService.State.STOPPED) {
                        // The live core owns its current credential material. Save only;
                        // user can explicitly select the new profile without removing TUN.
                        DirectProfiles.store(this, value);
                        MBoxEventLog.event(this, "PROFILE_SAVED_INACTIVE");
                        handler.post(() -> profileImportFinished(ui("Saved: ") + candidate.name + UiLanguage.text(this, " (choose profile to switch)", " (выберите профиль для переключения)")));
                    } else {
                        String name = ProfileStore.commitCandidate(this, candidate);
                        SubscriptionStore.saveDirect(this, value);
                        DirectProfiles.save(this, value);
                        MBoxEventLog.event(this, "PROFILE_IMPORTED");
                        handler.post(() -> profileImportFinished(ui("Imported: ") + name));
                    }
                } catch (Exception error) {
                    handler.post(() -> showImportError(new Exception("Profile import failed")));
                }
            }, "MBox-profile-import").start();
            AlertDialog.Builder confirm = new AlertDialog.Builder(this, R.style.MBoxDialog).setTitle(ui("Confirm MBox profile")).setMessage(message).setNegativeButton(ui("Cancel"), null);
            if (candidate.requiresDangerousConsent()) {
                confirm.setPositiveButton(ui("Review unsafe options"), (dialog, which) -> new AlertDialog.Builder(this, R.style.MBoxDialog)
                        .setTitle(ui("Unsafe developer options"))
                        .setMessage(java.util.Arrays.stream(candidate.securityWarningText().split("\n"))
                                .map(line -> UiLanguage.message(this, line)).collect(java.util.stream.Collectors.joining("\n"))
                                + "\n\n" + ui("These options can expose metadata or create a stable traffic fingerprint. Import only for an explicit diagnostic session."))
                        .setNegativeButton(ui("Cancel"), null)
                        .setPositiveButton(ui("Import unsafe profile"), (d, w) -> commit.run())
                        .show());
            } else {
                confirm.setPositiveButton(ui("Import"), (dialog, which) -> commit.run());
            }
            confirm.show();
        } catch (Exception error) {
            MBoxEventLog.event(this, "PROFILE_PARSE_FAILED");
            showImportError(error);
        }
    }
    private void profileImportFinished(String message) {
        if (link != null) link.setText("");
        uiMessage = message;
        if (currentPage == Page.PROFILE_PICKER) chooseProfiles(false);
        else if (currentPage == Page.PROFILES) showProfileHub();
        else if (currentPage == Page.HOME) refreshUi();
        else buildUi();
    }

    private void showImportError(Exception error) {
        // A persistent status message can be hidden by CONNECTING/FAILED states.
        // Show the failure without printing the secret provisioning link.
        String explanation = error.getMessage();
        if (explanation == null || explanation.trim().isEmpty()) explanation = "Unknown import error";
        explanation = UiLanguage.message(this, MBoxLogSanitizer.sanitize(explanation));
        uiMessage = "Import error: " + explanation;
        refreshUi();
        new AlertDialog.Builder(this, R.style.MBoxDialog)
                .setTitle(error instanceof SubscriptionStore.Denied || error instanceof SubscriptionStore.Failure
                        ? ui("Subscription") : ui("Profile import failed"))
                .setMessage(explanation)
                .setPositiveButton(ui("OK"), null)
                .show();
    }
    private void requestVpn() {
        if (connectPending) return;
        if (subscriptionConnecting) { uiMessage = "Profile operation in progress"; refreshUi(); return; }
        MBoxVpnService.State state = MBoxVpnService.getState();
        if (state != MBoxVpnService.State.STOPPED && state != MBoxVpnService.State.FAILED) {
            uiMessage = "VPN is already starting or running"; refreshUi(); return;
        }
        if (!ProfileStore.hasProfile(this)) {
            chooseProfiles(false); return;
        }
        if (TransportSettings.mode(this) == TransportPolicy.Mode.QUIC && !QuicLabTransport.configured(this)) {
            TransportSettings.show(this, this::buildUi);
            return;
        }
        SubscriptionStore.Denied expired = SubscriptionStore.expired(this);
        if (expired != null) { showImportError(expired); return; }
        connectPending = true;
        connectRequestedAt = android.os.SystemClock.elapsedRealtime();
        uiMessage = "";
        refreshUi();
        try {
            Intent prepare = VpnService.prepare(this);
            if (prepare != null) startActivityForResult(prepare, VPN_REQUEST);
            else startVpn();
        } catch (RuntimeException error) {
            connectPending = false;
            uiMessage = "Could not request VPN permission";
            refreshUi();
        }
    }
    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (TrafficPage.onResult(this, request, result, data)) return;
        if (request == EVENT_LOG_EXPORT_REQUEST) {
            if (result == RESULT_OK && data != null && data.getData() != null)
                MBoxEventLog.export(this, data.getData(), handler,
                        () -> eventExportMessage("Event log exported"),
                        () -> eventExportMessage("Event log export failed"));
            return;
        }
        if (request == LAB_PROFILE_FILE_REQUEST) {
            if (!getPackageName().equals("io.mbox.android.lab") ||
                    result != RESULT_OK || data == null || data.getData() == null) return;
            final Uri source = data.getData();
            new Thread(() -> {
                try (java.io.InputStream input = getContentResolver().openInputStream(source)) {
                    if (input == null) throw new java.io.IOException("Document unavailable");
                    java.io.ByteArrayOutputStream body = new java.io.ByteArrayOutputStream();
                    byte[] chunk = new byte[4096];
                    int n;
                    while ((n = input.read(chunk)) != -1) {
                        if (n > MAX_LAB_PROFILE_FILE - body.size())
                            throw new java.io.IOException("Profile file too large");
                        body.write(chunk, 0, n);
                    }
                    String raw = new String(body.toByteArray(),
                            java.nio.charset.StandardCharsets.UTF_8).trim();
                    if (!raw.startsWith("mbox://"))
                        throw new java.io.IOException("Selected file is not an MBox profile");
                    handler.post(() -> {
                        importLink(raw);
                    });
                } catch (Exception error) {
                    // Do not include file contents, sensitive URIs or exception
                    // arguments in logs or UI: the file contains a bearer PSK.
                    handler.post(() -> showImportError(
                            new Exception("Could not read a valid .mbox profile file")));
                }
            }, "MBox-lab-file-import").start();
            return;
        }
        if (request == VPN_REQUEST) {
            if (result == RESULT_OK) startVpn();
            else { connectPending = false; uiMessage = "VPN permission denied"; refreshUi(); }
        }
    }
    private void startVpn() {
        try {
            Intent intent = new Intent(this, MBoxVpnService.class)
                    .setAction(MBoxVpnService.ACTION_START);
            startForegroundService(intent);
        } catch (RuntimeException error) {
            connectPending = false;
            uiMessage = "Could not start VPN service";
            refreshUi();
        }
    }
    void refreshUi() {
        ReleaseUpdates.maybeCheck(this);
        if (currentPage == Page.HOME) updates.refresh();
        boolean hasProfile = ProfileStore.hasProfile(this);
        ProfileActions.bindHeading(compactUi ? provider : null, profile, SubscriptionStore.homeHeading(this, hasProfile ? ui("Profile: ") + ProfileStore.profileName(this) : ui("No profile")));
        subscriptionStatus.setText(SubscriptionStore.summary(this));
        if (updateProfileButton != null) {
            String action = subscriptionConnecting ? "Updating profile…"
                    : SubscriptionStore.activeId(this).isEmpty() ? "Import profile" : "Update profile";
            String label = ui(action);
            if (!label.contentEquals(updateProfileButton.getText())) updateProfileButton.setText(label);
            updateProfileButton.setEnabled(!subscriptionConnecting);
        }
        MBoxVpnService.State vpnState = MBoxVpnService.getState();
        if (eyebrow != null) {
            boolean connected = vpnState == MBoxVpnService.State.CONNECTED;
            eyebrow.setText(connected ? ui("PRIVATE CONNECTION") : UiLanguage.text(this, "VPN STATUS", "СОСТОЯНИЕ VPN"));
            eyebrow.setTextColor(getColor(connected ? R.color.mbox_accent : R.color.mbox_text));
        }
        if (connectPending && (vpnState != MBoxVpnService.State.STOPPED &&
                vpnState != MBoxVpnService.State.FAILED ||
                android.os.SystemClock.elapsedRealtime() - connectRequestedAt > 8000)) {
            connectPending = false;
        }
        boolean checkAccess = vpnState == MBoxVpnService.State.STOPPED && SubscriptionStore.needsAccessCheck(this);
        if (compactUi) ProfileActions.prepareStatus(status, vpnState);
        switch (vpnState) {
            case DISCONNECTED:
                status.setText(ui("Waiting for physical network…"));
                break;
            case CONNECTING:
            case VERIFYING:
            case RECOVERING:
                refreshProgress(vpnState);
                break;
            case CONNECTED:
                status.setText(ui("Connected via ") + MBoxVpnService.getActiveTransport());
                break;
            case FAILED:
                ProfileActions.failed(this, status, UiLanguage.message(this, MBoxVpnService.getLastError()));
                break;
            case SWITCHING:
                status.setText(ui("Switching VPN profile…"));
                break;
            case STOPPING:
                status.setText(ui("Disconnecting…"));
                break;
            case STOPPED:
            default:
                if (MBoxVpnService.paused()) {
                    status.setText(UiLanguage.text(this,"Paused · Lockdown blocks traffic","Пауза · Lockdown блокирует трафик"));
                } else if (checkAccess) {
                    ProfileActions.failed(this, status, SubscriptionStore.quotaBlocked(this) ? SubscriptionStore.quotaMessage(this) : QuotaRetry.accountMessage(this));
                } else if (!uiMessage.isEmpty()) {
                    status.setText(UiLanguage.message(this, uiMessage));
                } else if (!hasProfile) {
                    status.setText(ui("Import an mbox:// profile"));
                } else {
                    status.setText(ui("Ready"));
                }
                break;
        }
        status.setTextColor(vpnState == MBoxVpnService.State.CONNECTED
                ? getColor(R.color.mbox_accent)
                : vpnState == MBoxVpnService.State.FAILED || checkAccess
                ? ProfileActions.errorColor(this) : getColor(R.color.mbox_text));
        disconnectButton.setText(ui(vpnState == MBoxVpnService.State.STOPPING
                ? "Disconnecting…" : vpnState == MBoxVpnService.State.CONNECTED
                ? "Disconnect" : "Stop connection"));
        if (vpnState == MBoxVpnService.State.FAILED) disconnectButton.setText(UiLanguage.text(this,"Stop","Стоп"));
        connectButton.setEnabled(!subscriptionConnecting && !connectPending &&
                vpnState != MBoxVpnService.State.STOPPING &&
                vpnState != MBoxVpnService.State.SWITCHING &&
                vpnState != MBoxVpnService.State.CONNECTING &&
                vpnState != MBoxVpnService.State.VERIFYING &&
                vpnState != MBoxVpnService.State.RECOVERING &&
                vpnState != MBoxVpnService.State.CONNECTED);
        disconnectButton.setEnabled(vpnState == MBoxVpnService.State.SWITCHING ||
                vpnState == MBoxVpnService.State.DISCONNECTED ||
                vpnState == MBoxVpnService.State.CONNECTING ||
                vpnState == MBoxVpnService.State.VERIFYING ||
                vpnState == MBoxVpnService.State.RECOVERING ||
                vpnState == MBoxVpnService.State.CONNECTED ||
                vpnState == MBoxVpnService.State.FAILED);
        String connectLabel = connectPending ? ui("Starting…") : !hasProfile ? ui("Choose profile") :
                checkAccess ? UiLanguage.text(this, "Check access", "Проверить доступ") : ui("Connect");
        if (!connectLabel.contentEquals(connectButton.getText())) connectButton.setText(connectLabel);
        if (compactUi) {
            boolean running = vpnState == MBoxVpnService.State.STOPPING ||
                    vpnState == MBoxVpnService.State.SWITCHING ||
                    vpnState == MBoxVpnService.State.DISCONNECTED ||
                    vpnState == MBoxVpnService.State.CONNECTING ||
                    vpnState == MBoxVpnService.State.VERIFYING ||
                    vpnState == MBoxVpnService.State.RECOVERING ||
                    vpnState == MBoxVpnService.State.CONNECTED ||
                    vpnState == MBoxVpnService.State.FAILED;
            // Keep the spotlight target measurable even on a fresh install with no VPN.
            boolean previewReconnect = guideVisible && guideStep == 3;
            boolean canReconnect = !MBoxVpnService.paused() && ProfileActions.canReconnect(vpnState);
            reconnectButton.setVisibility(previewReconnect || running ? View.VISIBLE : View.GONE);
            boolean enabled = canReconnect && !guideVisible && android.os.SystemClock.uptimeMillis() >= reconnectEnabledAt;
            reconnectButton.setEnabled(enabled);
            reconnectButton.setAlpha(enabled || previewReconnect ? 1f : 0.45f);
            connectButton.setVisibility(running ? View.GONE : View.VISIBLE);
            disconnectButton.setVisibility(running ? View.VISIBLE : View.GONE);
        }
    }
    private void maybeRequestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= 33 &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, NOTIFICATION_REQUEST);
        }
    }

    private void refreshProgress(MBoxVpnService.State vpnState) {
        if (!ProfileActions.inProgress(vpnState)) return;
        String phase = UiLanguage.message(this, MBoxVpnService.getConnectionPhase());
        String error = vpnState == MBoxVpnService.State.RECOVERING ? MBoxVpnService.getLastError() : "";
        ProfileActions.progress(this, status, vpnState, phase,
                error.isEmpty() ? "" : ui("Cause: ") + UiLanguage.message(this, error));
    }
}
