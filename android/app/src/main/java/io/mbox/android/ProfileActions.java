package io.mbox.android;

import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.ImageButton;
import android.widget.LinearLayout;

/** The selector fills the row whenever reconnect is hidden. */
final class ProfileActions {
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
        chooseLocation.setMinHeight(a.dp(48));
        chooseLocation.setPadding(a.dp(8), a.dp(6), a.dp(8), a.dp(6));

        reconnectButton.setImageResource(R.drawable.ic_mbox_reconnect);
        reconnectButton.setContentDescription(UiLanguage.text(a, "Reconnect", "Переподключиться"));
        reconnectButton.setTooltipText(reconnectButton.getContentDescription());
        reconnectButton.setPadding(0, 0, 0, 0);
        LinearLayout profileActions = new LinearLayout(a);
        profileActions.setOrientation(LinearLayout.HORIZONTAL);
        profileActions.setGravity(Gravity.CENTER_VERTICAL);
        profileActions.addView(chooseLocation, new LinearLayout.LayoutParams(0, -2, 1f));
        LinearLayout.LayoutParams reconnectLayout = new LinearLayout.LayoutParams(a.dp(48), a.dp(48));
        reconnectLayout.setMarginStart(a.dp(12));
        profileActions.addView(reconnectButton, reconnectLayout);
        LinearLayout.LayoutParams profileRow = new LinearLayout.LayoutParams(-1, -2);
        profileRow.topMargin = a.dp(12);
        panel.addView(profileActions, profileRow);
    }
}
