package io.mbox.android;

import android.content.Context;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.style.ForegroundColorSpan;

/** Render selection separately from owner-controlled profile names. */
final class ProfilePickerLabels {
    static final String SELECTED = String.valueOf((char) 1);

    static CharSequence[] color(Context context, String[] labels) {
        CharSequence[] result = new CharSequence[labels.length];
        for (int i = 0; i < labels.length; i++) {
            String label = labels[i];
            if (label.startsWith(SELECTED)) {
                SpannableString selected = new SpannableString("● " + label.substring(SELECTED.length()));
                selected.setSpan(new ForegroundColorSpan(context.getColor(R.color.mbox_accent)),
                        0, 1, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
                result[i] = selected;
            } else result[i] = label;
        }
        return result;
    }
    private ProfilePickerLabels() {}
}
