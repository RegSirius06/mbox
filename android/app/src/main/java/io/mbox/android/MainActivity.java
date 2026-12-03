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
import android.widget.LinearLayout;
import android.view.Gravity;
import android.view.View;
import android.widget.ScrollView;
import android.widget.TextView;

/** Small control surface for one imported MBox profile. */
public class MainActivity extends Activity {
    private static final int VPN_REQUEST = 1001;
    private static final int NOTIFICATION_REQUEST = 1002;
    private static final int LAB_PROFILE_FILE_REQUEST = 1003;
    private static final int LAB_LOG_EXPORT_REQUEST = 1004;
    private static final int MAX_LAB_PROFILE_FILE = 64 * 1024;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable refreshTask = new Runnable() {
        @Override
        public void run() {
            refreshUi();
            // Only refresh the visible Activity once per second.
            handler.postDelayed(this, 1000);
        }
    };

    private EditText link;
    private TextView profile;
    private TextView status;
    private TextView subscriptionStatus;
    private boolean subscriptionConnecting;
    private boolean connectPending;
    private long connectRequestedAt;
    private Button connectButton;
    private Button disconnectButton;
    private Button updateProfileButton;
    private Button udpLabButton;
    private Button quicLabButton;
    private boolean compactUi;
    // MBOX_BETA43_POLISH: hidden read-only diagnostics, unlocked by seven logo taps.
    private int diagnosticTaps;

    // MBOX_BETA43_NATIVE_SCREENS: screens are real Activity content, not dialog windows.
    private enum Page { HOME, SETTINGS, PROFILES, SUBSCRIPTIONS, LANGUAGE, DELETE_PROFILE, DIAGNOSTICS }
    private Page currentPage = Page.HOME;
    private TextView diagnosticsView;
    private final UpdatePanel.DialogController updates = new UpdatePanel.DialogController(this);
    private long lastDiagnosticsRedraw;
    private long firstEasterTapAt;

    private String uiMessage = "";

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (state == null) ReleaseUpdates.beginTest(this);
        buildUi();
        maybeRequestNotificationPermission();
        ReleaseUpdates.dismiss(this);
        if (getIntent() != null && MBoxTileService.ACTION_CONNECT_FROM_TILE.equals(getIntent().getAction())) {
            requestVpn();
        } else {
            handleIntent(getIntent());
        }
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
        if (intent != null && MBoxVpnService.ACTION_OPEN_STATUS.equals(intent.getAction())) {
            buildUi();
            return;
        }
        handleIntent(intent);
    }

    @Override
    protected void onStart() { super.onStart(); updates.start(); }

    @Override
    protected void onStop() { updates.stop(); super.onStop(); }

    @Override
    protected void onResume() {
        super.onResume();
        handler.post(refreshTask);
        // A cold/opened Activity checks the public release API independently of the VPN.
        // The request is asynchronous and rate-limited by ReleaseUpdates.
        ReleaseUpdates.maybeCheck(this);
        // Refresh only while the VPN is stopped. Never force a subscription
        // network request through an active or transitioning VPN tunnel.
        if (SubscriptionStore.isConfigured(this) &&
                MBoxVpnService.getState() == MBoxVpnService.State.STOPPED) {
            refreshSubscription(false);
        }
    }

    @Override
    protected void onPause() {
        handler.removeCallbacks(refreshTask);
        super.onPause();
    }

    // MBOX_BETA43_UX_LANGUAGE: preference is app-local, without VPN restart.
    private String ui(String english) { return UiLanguage.text(this, english); }

    private void buildUi() {
        currentPage = Page.HOME;
        diagnosticsView = null;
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
        // Easter egg: seven taps on the logo within four seconds, no visible
        // diagnostics entry or accessibility hint revealing the trigger.
        title.setOnClickListener(v -> {
            long now = android.os.SystemClock.elapsedRealtime();
            if (diagnosticTaps == 0 || now - firstEasterTapAt > 4000) {
                diagnosticTaps = 0;
                firstEasterTapAt = now;
            }
            if (++diagnosticTaps >= 7) {
                diagnosticTaps = 0;
                showDiagnostics();
            }
        });
        title.setTextSize(28);

        profile = new TextView(this);
        profile.setContentDescription("Open profiles and subscriptions");
        profile.setOnClickListener(v -> showProfileHub());
        status = new TextView(this);
        subscriptionStatus = new TextView(this);
        subscriptionStatus.setTextSize(12);
        subscriptionStatus.setGravity(Gravity.CENTER);

        connectButton = new Button(this);
        connectButton.setText(ui("Connect"));
        connectButton.setOnClickListener(v -> requestVpn());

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

            TextView eyebrow = new TextView(this);
            eyebrow.setText(ui("PRIVATE CONNECTION"));
            eyebrow.setTextSize(11);
            eyebrow.setLetterSpacing(0.16f);
            eyebrow.setTextColor(getColor(R.color.mbox_accent));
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
            profile.setTextColor(Color.rgb(200, 213, 230));
            subscriptionStatus.setTextColor(Color.rgb(139, 161, 182));
            status.setGravity(Gravity.CENTER);
            status.setTextSize(19);
            status.setTypeface(null, Typeface.BOLD);
            status.setPadding(0, dp(12), 0, dp(8));
            panel.addView(profile);
            panel.addView(subscriptionStatus);
            // Profile selector is one tap away; visible copy is "Choose profile", not "Choose location / profile".
            Button chooseLocation = new Button(this);
            chooseLocation.setAllCaps(false);
            chooseLocation.setText(ui("Choose profile"));
            chooseLocation.setContentDescription(ui("Choose profile"));
            chooseLocation.setOnClickListener(v -> chooseLocationFromHome());
            GradientDrawable locationBackground = new GradientDrawable();
            locationBackground.setColor(getColor(R.color.mbox_surface_alt));
            locationBackground.setCornerRadius(dp(16));
            locationBackground.setStroke(dp(1), getColor(R.color.mbox_border));
            chooseLocation.setBackground(locationBackground);
            chooseLocation.setBackgroundTintList(null);
            chooseLocation.setTextColor(getColor(R.color.mbox_text));
            chooseLocation.setTextSize(15);
            LinearLayout.LayoutParams profileAction = new LinearLayout.LayoutParams(-1, dp(48));
            profileAction.topMargin = dp(12);
            panel.addView(chooseLocation, profileAction);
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
            root.addView(connectButton, new LinearLayout.LayoutParams(-1, dp(60)));
            root.addView(disconnectButton, new LinearLayout.LayoutParams(-1, dp(60)));

            Button settings = new Button(this);
            settings.setText(ui("Profiles & settings"));
            settings.setOnClickListener(v -> showSettingsHome());
            // Exactly three home actions: connect/stop, update/import, settings.
            for (Button secondary : new Button[]{updateProfileButton, settings}) {
                secondary.setAllCaps(false);
                secondary.setTextSize(15);
                secondary.setTextColor(getColor(R.color.mbox_text));
                GradientDrawable background = new GradientDrawable();
                background.setColor(getColor(R.color.mbox_surface));
                background.setCornerRadius(dp(16));
                background.setStroke(dp(1), getColor(R.color.mbox_border));
                secondary.setBackground(background);
                secondary.setBackgroundTintList(null);
                LinearLayout.LayoutParams layout = new LinearLayout.LayoutParams(-1, dp(54));
                layout.topMargin = dp(12);
                root.addView(secondary, layout);
            }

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
            if (AppRuntime.udpLabEnabled(this)) {
                udpLabButton = new Button(this);
                udpLabButton.setText(ui("UDP Lab: STUN through VPN"));
                udpLabButton.setOnClickListener(v -> runUdpProbe());
                root.addView(udpLabButton);
                if (QuicLabTransport.configured(this)) {
                    quicLabButton = new Button(this);
                    quicLabButton.setOnClickListener(v -> {
                        if (MBoxVpnService.getState() != MBoxVpnService.State.STOPPED) {
                            uiMessage = "Disconnect the VPN before switching transport";
                        } else {
                            TransportPolicy.Mode selected = QuicLabTransport.cycleMode(this);
                            uiMessage = selected == TransportPolicy.Mode.AUTO
                                    ? "Auto: prefer QUIC, fall back to HTTPS via REG.RU"
                                    : selected == TransportPolicy.Mode.HTTPS
                                    ? "HTTPS only: REG.RU relay"
                                    : "QUIC only: direct VPS UDP";
                        }
                        refreshUi();
                    });
                    root.addView(quicLabButton);
                }
            }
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
    private LinearLayout openPage(String heading, String subtitle, Page page) {
        currentPage = page;
        diagnosticsView = null;
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(getColor(R.color.mbox_bg));
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        if (page == Page.DIAGNOSTICS) {
            content.setPadding(dp(28), dp(28), dp(28), dp(36));
        } else {
            content.setPadding(dp(22), dp(18), dp(22), dp(30));
        }

        TextView back = new TextView(this);
        back.setText(ui("‹  Back"));
        back.setContentDescription("Back to MBox");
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
        lead.setPadding(0, dp(10), 0, dp(page == Page.DIAGNOSTICS ? 34 : 26));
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

    private void addPageAction(LinearLayout content, String title, String subtitle,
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
        TextView name = new TextView(this);
        name.setText(ui(title.replace("  ✓", "")) + (title.endsWith("  ✓") ? "  ✓" : "") + "  ›");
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
    }

    private void navigateBack() {
        if (currentPage == Page.HOME) {
            super.onBackPressed();
        } else if (currentPage == Page.DELETE_PROFILE || currentPage == Page.SUBSCRIPTIONS) {
            showProfileHub();
        } else if (currentPage == Page.LANGUAGE || currentPage == Page.PROFILES) {
            showSettingsHome();
        } else {
            buildUi();
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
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
        // MBOX_BETA43_RELEASE_UPDATES_FINAL: clipboard is two taps from home.
        addPageAction(content, "Import from clipboard", "Read a link from your clipboard",
                this::importFromClipboard);
        if (getPackageName().equals("io.mbox.android.lab")) {
            addPageAction(content,
                    UiLanguage.text(this, "Import .mbox file (Lab)", "Импорт .mbox-файла (Lab)"),
                    UiLanguage.text(this, "Choose a local test profile", "Выбрать локальный тестовый профиль"),
                    this::pickLabProfileFile);
        }
        addPageAction(content, "Profiles & subscriptions", "Manage accounts and endpoints",
                this::showProfileHub);
        addPageAction(content, "Language", "Use device language or choose manually",
                this::showLanguagePage);
        addPageAction(content, "Import a link", "Add an mbox:// profile or HTTPS subscription",
                this::showImportDialog);
        // Subscription operations are in Profiles; lab tools
        // remain accessible only from the seven-tap diagnostics easter egg.
    }

    // MBOX_BETA5_SIMPLE_PROFILE_HUB: three everyday actions; maintenance is secondary.
    private void showProfileHub() {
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

        addPageAction(content, "Change location", "Choose a saved location, even while connected",
                this::chooseLocationFromHome);
        addPageAction(content, "Add connection", "Paste a profile link or subscription URL",
                this::showImportDialog);
        addPageAction(content, "My subscriptions", "View and update saved subscriptions",
                this::showSubscriptions);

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

    private String diagnosticsSnapshot() {
        android.app.NotificationManager manager = (android.app.NotificationManager)
                getSystemService(NOTIFICATION_SERVICE);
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

    private void showDiagnostics() {
        LinearLayout content = openPage("Diagnostics", "Connection status and advanced settings.",
                Page.DIAGNOSTICS);
        UpdatePanel.addBetaToggle(this, content);
        if (ReleaseUpdates.production(this)) {
            addPageAction(content,
                    UiLanguage.text(this, "Test app update", "Тест обновления приложения"),
                    UiLanguage.text(this, "Choose a release for the next launch only", "Выбрать релиз только для следующего запуска"),
                    () -> ReleaseUpdates.chooseTest(this));
        }
        diagnosticsView = new TextView(this);
        diagnosticsView.setTextSize(14);
        diagnosticsView.setTextColor(getColor(R.color.mbox_text));
        diagnosticsView.setTextIsSelectable(true);
        diagnosticsView.setLineSpacing(dp(5), 1f);
        diagnosticsView.setPadding(dp(22), dp(26), dp(22), dp(26));
        GradientDrawable background = new GradientDrawable();
        background.setColor(getColor(R.color.mbox_surface));
        background.setCornerRadius(dp(18));
        background.setStroke(dp(1), getColor(R.color.mbox_border));
        diagnosticsView.setBackground(background);
        diagnosticsView.setText(diagnosticsSnapshot());
        LinearLayout.LayoutParams diagnosticsParams = new LinearLayout.LayoutParams(-1, -2);
        diagnosticsParams.bottomMargin = dp(18);
        content.addView(diagnosticsView, diagnosticsParams);
        addPageAction(content, "Transport settings", "Available while VPN is stopped", () -> TransportSettings.show(this));
        addPageAction(content, "UDP routing (developer)", "AUTO / STREAMS only / DATAGRAM only", () -> TransportSettings.showUdpMode(this));
        addPageAction(content, "UDP Lab: STUN through VPN", "Check public UDP IP through active MBox VPN", this::runUdpProbe);
        addPageAction(content, "Export event logs", "Save a private, bounded event journal", this::exportEventLogs);
        addPageAction(content,
                UiLanguage.text(this, "Recovery grace", "Время ожидания восстановления"),
                MBoxVpnService.recoveryGraceMinutes(this) + " min",
                this::showRecoveryGraceDialog);
        addPageAction(content, "Clear event logs", "Delete this app's journal", this::confirmClearEventLogs);
        lastDiagnosticsRedraw = android.os.SystemClock.elapsedRealtime();
    }

    private void showRecoveryGraceDialog() {
        final int[] values = {1, 5, 15, 30};
        final String[] options = {"1 min", "5 min", "15 min", "30 min"};
        int current = MBoxVpnService.recoveryGraceMinutes(this);
        int selected = 2;
        for (int i = 0; i < values.length; i++) {
            if (values[i] == current) selected = i;
        }
        new AlertDialog.Builder(this, R.style.MBoxDialog)
                .setTitle(UiLanguage.text(this, "Recovery grace", "Ожидание восстановления"))
                .setSingleChoiceItems(options, selected, (dialog, index) -> {
                    MBoxVpnService.setRecoveryGraceMinutes(this, values[index]);
                    dialog.dismiss();
                    showDiagnostics();
                })
                .setNegativeButton(ui("Cancel"), null)
                .show();
    }

    private void confirmClearEventLogs() {
        new AlertDialog.Builder(this, R.style.MBoxDialog)
                .setTitle(ui("Clear event logs"))
                .setMessage(ui("Delete locally stored event logs?"))
                .setNegativeButton(ui("Cancel"), null)
                .setPositiveButton(ui("Clear"), (d, w) ->
                        MBoxEventLog.clear(this, handler, () -> {
                            uiMessage = "Event logs cleared";
                            showDiagnostics();
                        })).show();
    }

    private void exportEventLogs() {
        Intent document = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        document.addCategory(Intent.CATEGORY_OPENABLE);
        document.setType("text/plain");
        document.putExtra(Intent.EXTRA_TITLE, "MBox-events-" +
                java.time.LocalDate.now(java.time.ZoneOffset.UTC) + ".log");
        try { startActivityForResult(document, LAB_LOG_EXPORT_REQUEST); }
        catch (android.content.ActivityNotFoundException error) {
            uiMessage = "Document picker unavailable";
            refreshUi();
        }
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
        if (!vpnStopped() || subscriptionConnecting) return;
        subscriptionConnecting = true;
        new Thread(() -> {
            try {
                String id = SubscriptionStore.importUrl(this, url);
                if (MBoxVpnService.getState() != MBoxVpnService.State.STOPPED)
                    throw new Exception("VPN started while downloading subscription");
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
                ui("Refresh subscription"), ui("Remove locally")};
        new AlertDialog.Builder(this, R.style.MBoxDialog).setTitle(ui("Subscription"))
                .setItems(choices, (dialog, which) -> {
                    switch (which) {
                        case 0: showSubscriptionEndpoints(id); break;
                        case 1:
                            if (!vpnStopped()) { showStopVpnForEditing(); return; }
                            try { SubscriptionStore.activate(this, id); uiMessage = "Subscription selected"; refreshUi(); }
                            catch (Exception error) { showImportError(error); }
                            break;
                        case 2:
                            if (vpnStopped()) refreshOneSubscription(id); else showStopVpnForEditing();
                            break;
                        case 3:
                            if (!vpnStopped()) { showStopVpnForEditing(); return; }
                            new AlertDialog.Builder(this, R.style.MBoxDialog)
                                    .setTitle(ui("Remove subscription?"))
                                    .setMessage(ui("The local subscription will be removed. This does not revoke the server link or delete your last active VPN profile."))
                                    .setNegativeButton(ui("Cancel"), null)
                                    .setPositiveButton(ui("Remove"), (d, w) -> {
                                        try { SubscriptionStore.remove(this, id); uiMessage = "Subscription removed"; showSubscriptions(); }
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
    private void chooseProfiles(boolean localOnly) {
        new Thread(() -> {
            try {
                final java.util.List<String> labels = new java.util.ArrayList<>();
                final java.util.List<Runnable> selections = new java.util.ArrayList<>();
                // Listing may migrate old direct-profile filenames and selected ID.
                // Read the active marker only after that migration is complete.
                java.util.List<DirectProfiles.Entry> localEntries = DirectProfiles.list(this);
                String active = DirectProfiles.active(this);
                for (DirectProfiles.Entry item : localEntries) {
                    labels.add((item.id.equals(active) ? "● " : "") + ProfileFlag.label(item.name) + " · local");
                    selections.add(() -> selectDirectProfile(item.id));
                }
                if (!localOnly) for (String id : SubscriptionStore.ids(this)) {
                    String[] endpoints = SubscriptionStore.labels(this, id);
                    for (int index = 0; index < endpoints.length; index++) {
                        final int selected = index;
                        labels.add(endpoints[index] + " · subscription");
                        selections.add(() -> selectSubscriptionProfile(id, selected));
                    }
                }
                labels.add(ui("Import another profile"));
                selections.add(this::showImportDialog);
                handler.post(() -> new AlertDialog.Builder(this, R.style.MBoxDialog)
                        .setTitle(ui(localOnly ? "Local profiles" : "Choose profile"))
                        .setItems(ProfilePickerLabels.color(this, labels.toArray(new String[0])), (d, which) -> selections.get(which).run())
                        .setNegativeButton(ui("Cancel"), null).show());
            } catch (Exception error) {
                handler.post(() -> showImportError(new Exception("Cannot read saved profiles")));
            }
        }, "MBox-profile-list").start();
    }
    private void selectDirectProfile(String id) {
        requestProfileSelection(MBoxVpnService.ACTION_SWITCH_DIRECT, id, -1);
    }
    private void selectSubscriptionProfile(String id, int index) {
        requestProfileSelection(MBoxVpnService.ACTION_SWITCH_SUBSCRIPTION, id, index);
    }
    private void requestProfileSelection(String action, String id, int index) {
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
        new Thread(() -> {
            try {
                String[] items = SubscriptionStore.labels(this, id);
                handler.post(() -> new AlertDialog.Builder(this, R.style.MBoxDialog)
                        .setTitle(ui("Choose profile"))
                        .setItems(ProfilePickerLabels.color(this, items), (d, index) -> selectSubscriptionProfile(id, index))
                        .setNegativeButton(ui("Cancel"), null).show());
            } catch (Exception ex) {
                handler.post(() -> showImportError(new Exception("Could not load subscription endpoints")));
            }
        }, "MBox-sub-profile-list").start();
    }
    private void refreshOneSubscription(String id) {
        if (!vpnStopped() || subscriptionConnecting) return;
        subscriptionConnecting = true;
        new Thread(() -> {
            try {
                SubscriptionStore.refreshOneForUi(this,id);
                if (MBoxVpnService.getState() != MBoxVpnService.State.STOPPED)
                    throw new Exception("VPN started while refreshing subscription");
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
                if (MBoxVpnService.getState() != MBoxVpnService.State.STOPPED)
                    throw new Exception("VPN started while refreshing subscriptions");
                if (!notify) {
                    // Keep resume fast: refresh only the ACTIVE subscription.
                    // Other subscriptions are refreshed explicitly in Settings.
                    String id = SubscriptionStore.activeId(this);
                    if (!id.isEmpty()) {
                        SubscriptionStore.refreshOneForUi(this,id);
                        SubscriptionStore.applySelected(this);
                    }
                    handler.post(() -> {subscriptionConnecting=false;refreshUi();});
                } else {
                    int[] result = SubscriptionStore.refreshAll(this);
                    SubscriptionStore.applySelected(this);
                    handler.post(() -> {
                        subscriptionConnecting=false;
                        uiMessage = "Updated " + result[0] + ", failed " + result[1];
                        refreshUi();
                    });
                }
            } catch(Exception ex) {
                handler.post(() -> {subscriptionConnecting=false;if (notify) showImportError(ex);});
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
    private void runUdpProbe() {
        if (MBoxVpnService.getState() != MBoxVpnService.State.CONNECTED) {
            return;
        }
        if (udpLabButton != null) udpLabButton.setEnabled(false);
        new Thread(() -> {
            String result = UdpLabProbe.run(getApplicationContext());
            handler.post(() -> {
                if (udpLabButton != null) udpLabButton.setEnabled(true);
                new AlertDialog.Builder(this, R.style.MBoxDialog)
                        .setTitle(ui("MBox UDP laboratory"))
                        .setMessage(result + "\n\nA successful STUN response is not a leak audit.")
                        .setPositiveButton(ui("OK"), null)
                        .show();
            });
        }, "MBox-udp-probe").start();
    }
    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }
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
        try {
            ProfileStore.Candidate candidate = ProfileStore.parseLink(value);
            String message = "Profile: " + candidate.name + "\nClient: " + candidate.clientId + "\nEndpoint: " + candidate.endpoint + "\n\nServer key SHA-256:\n" + candidate.serverFingerprint + "\n\nVerify this fingerprint over a trusted channel before replacing the active profile." +
                    (candidate.quicUrl.isEmpty() ? "" : "\n\nQUIC: " + candidate.quicUrl + "\nQUIC certificate SHA-256: " + candidate.quicCertificateFingerprint);
            Runnable commit = () -> new Thread(() -> {
                try {
                    if (MBoxVpnService.getState() != MBoxVpnService.State.STOPPED) {
                        // The live core owns its current credential material. Save only;
                        // user can explicitly select the new profile without removing TUN.
                        DirectProfiles.store(this, value);
                        MBoxEventLog.event(this, "PROFILE_SAVED_INACTIVE");
                        handler.post(() -> { link.setText("");
                            uiMessage = "Saved: " + candidate.name + " (choose profile to switch)";
                            refreshUi(); });
                    } else {
                        String name = ProfileStore.commitCandidate(this, candidate);
                        SubscriptionStore.saveDirect(this, value);
                        DirectProfiles.save(this, value);
                        MBoxEventLog.event(this, "PROFILE_IMPORTED");
                        handler.post(() -> { link.setText(""); uiMessage = "Imported: " + name; refreshUi(); });
                    }
                } catch (Exception error) {
                    handler.post(() -> showImportError(new Exception("Profile import failed")));
                }
            }, "MBox-profile-import").start();
            AlertDialog.Builder confirm = new AlertDialog.Builder(this, R.style.MBoxDialog).setTitle(ui("Confirm MBox profile")).setMessage(message).setNegativeButton(ui("Cancel"), null);
            if (candidate.requiresDangerousConsent()) {
                confirm.setPositiveButton(ui("Review unsafe options"), (dialog, which) -> new AlertDialog.Builder(this, R.style.MBoxDialog)
                        .setTitle(ui("Unsafe developer options"))
                        .setMessage(candidate.securityWarningText() + "\n\nThese options can expose metadata or create a stable traffic fingerprint. Import only for an explicit diagnostic session.")
                        .setNegativeButton(ui("Cancel"), null)
                        .setPositiveButton(ui("Import unsafe profile"), (d, w) -> commit.run())
                        .show());
            } else {
                confirm.setPositiveButton(ui("Import"), (dialog, which) -> commit.run());
            }
            confirm.show();
        } catch (Exception error) { showImportError(error); }
    }
    private void showImportError(Exception error) {
        // A persistent status message can be hidden by CONNECTING/FAILED states.
        // Show the failure without printing the secret provisioning link.
        String explanation = error.getMessage();
        if (explanation == null || explanation.trim().isEmpty()) explanation = "Unknown import error";
        explanation = MBoxLogSanitizer.sanitize(explanation);
        uiMessage = "Import error: " + explanation;
        refreshUi();
        new AlertDialog.Builder(this, R.style.MBoxDialog)
                .setTitle(ui("Profile import failed"))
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
            uiMessage = "Choose a profile first"; refreshUi(); return;
        }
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
        if (request == LAB_LOG_EXPORT_REQUEST) {
            if (result == RESULT_OK && data != null && data.getData() != null)
                MBoxEventLog.export(this, data.getData(), handler,
                        () -> { uiMessage = "Event log exported"; refreshUi(); },
                        () -> { uiMessage = "Event log export failed"; refreshUi(); });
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
    private void refreshUi() {
        // Rate-limited release discovery on the physical network.
        ReleaseUpdates.maybeCheck(this);
        if (currentPage == Page.HOME) updates.refresh();
        if (currentPage == Page.DIAGNOSTICS && diagnosticsView != null) {
            long now = android.os.SystemClock.elapsedRealtime();
            if (now - lastDiagnosticsRedraw >= 2000) {
                lastDiagnosticsRedraw = now;
                diagnosticsView.setText(diagnosticsSnapshot());
            }
        }
        boolean hasProfile = ProfileStore.hasProfile(this);
        profile.setText(SubscriptionStore.homeHeading(this, hasProfile ? ui("Profile: ") + ProfileStore.profileName(this) : ui("No profile")));
        subscriptionStatus.setText(SubscriptionStore.summary(this));
        if (updateProfileButton != null) {
            String action = subscriptionConnecting ? "Updating profile…"
                    : SubscriptionStore.activeId(this).isEmpty() ? "Import profile" : "Update profile";
            String label = ui(action);
            if (!label.contentEquals(updateProfileButton.getText())) updateProfileButton.setText(label);
            updateProfileButton.setEnabled(!subscriptionConnecting);
        }
        MBoxVpnService.State vpnState = MBoxVpnService.getState();
        if (connectPending && (vpnState != MBoxVpnService.State.STOPPED &&
                vpnState != MBoxVpnService.State.FAILED ||
                android.os.SystemClock.elapsedRealtime() - connectRequestedAt > 8000)) {
            connectPending = false;
        }
        switch (vpnState) {
            case DISCONNECTED:
                status.setText(ui("Waiting for physical network…"));
                break;
            case CONNECTING:
                status.setText(ui("Connecting via ") + MBoxVpnService.getActiveTransport() +
                        "\n" + MBoxVpnService.getConnectionPhase());
                break;
            case VERIFYING:
                status.setText(ui("Verifying remote ") + MBoxVpnService.getActiveTransport() +
                        " session…\n" + MBoxVpnService.getConnectionPhase());
                break;
            case RECOVERING:
                status.setText(ui("Recovering ") + MBoxVpnService.getActiveTransport() +
                        "\n" + MBoxVpnService.getConnectionPhase() +
                        (MBoxVpnService.getLastError().isEmpty() ? "" : "\n" + ui("Cause: ") + MBoxVpnService.getLastError()));
                break;
            case CONNECTED:
                // Protocol phases belong in the hidden diagnostics, not on the home screen.
                status.setText(ui("Connected via ") + MBoxVpnService.getActiveTransport());
                break;
            case FAILED:
                status.setText(ui("Error: ") + MBoxVpnService.getLastError());
                break;
            case SWITCHING:
                status.setText(ui("Switching VPN profile…"));
                break;
            case STOPPING:
                status.setText(ui("Disconnecting…"));
                break;
            case STOPPED:
            default:
                if (!uiMessage.isEmpty()) {
                    status.setText(uiMessage);
                } else if (!hasProfile) {
                    status.setText(ui("Import an mbox:// profile"));
                } else {
                    status.setText(ui("Ready"));
                }
                break;
        }
        // Reflect the live transport state without adding a separate UI model.
        status.setTextColor(vpnState == MBoxVpnService.State.CONNECTED
                ? getColor(R.color.mbox_accent)
                : vpnState == MBoxVpnService.State.FAILED
                ? Color.rgb(250, 150, 150)
                : Color.rgb(238, 243, 249));
        disconnectButton.setText(vpnState == MBoxVpnService.State.STOPPING
                ? "Disconnecting…" : vpnState == MBoxVpnService.State.CONNECTED
                ? "Disconnect" : "Stop connection");
        connectButton.setText(connectPending ? ui("Starting…") :
                vpnState == MBoxVpnService.State.FAILED ? ui("Retry") : ui("Connect"));
        if (quicLabButton != null) {
            TransportPolicy.Mode selected = QuicLabTransport.mode(this);
            quicLabButton.setText(selected == TransportPolicy.Mode.AUTO
                    ? "Transport: AUTO (QUIC → HTTPS via REG.RU) · tap for HTTPS"
                    : selected == TransportPolicy.Mode.HTTPS
                    ? "Transport: HTTPS via REG.RU · tap for QUIC"
                    : "Transport: QUIC direct to VPS · tap for AUTO");
            quicLabButton.setEnabled(vpnState == MBoxVpnService.State.STOPPED);
        }
        connectButton.setEnabled(hasProfile && !subscriptionConnecting && !connectPending &&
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
        String connectLabel = connectPending ? ui("Starting…") :
                vpnState == MBoxVpnService.State.FAILED ? ui("Retry") : ui("Connect");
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
            connectButton.setVisibility(running ? View.GONE : View.VISIBLE);
            disconnectButton.setVisibility(running || vpnState == MBoxVpnService.State.FAILED
                    ? View.VISIBLE : View.GONE);
            if (vpnState == MBoxVpnService.State.FAILED) {
                // Terminal failure is the one case where Retry and Stop are both needed.
                connectButton.setVisibility(View.VISIBLE);
            }
        }
    }
    private void maybeRequestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= 33 &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, NOTIFICATION_REQUEST);
        }
    }
}
