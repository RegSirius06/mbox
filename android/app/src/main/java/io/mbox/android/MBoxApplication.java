package io.mbox.android;

import android.app.Application;
import android.provider.Settings;

public final class MBoxApplication extends Application {
    @Override public void onCreate() {
        super.onCreate();
        MBoxEventLog.event(this, "APP_PROCESS_STARTED");
        try {
            int boot = Settings.Global.getInt(getContentResolver(), Settings.Global.BOOT_COUNT, -1);
            if (boot < 0) return;
            android.content.SharedPreferences prefs = getSharedPreferences("mbox-vpn-state", MODE_PRIVATE);
            int last = prefs.getInt("boot_count", -1);
            if (last >= 0 && last < boot) MBoxEventLog.event(this, "ANDROID_REBOOT_OBSERVED");
            prefs.edit().putInt("boot_count", boot).apply();
        } catch (RuntimeException unavailable) { /* OEM does not expose a boot count. */ }
    }
}
