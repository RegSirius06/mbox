package io.mbox.android;

import android.content.Context;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.style.ForegroundColorSpan;

/** Color only the existing selected-profile marker, not owner-provided emoji or text. */
final class ProfilePickerLabels {
    static CharSequence[] color(Context context, String[] labels) {
        CharSequence[] result = new CharSequence[labels.length];
        for (int i = 0; i < labels.length; i++) {
            if (labels[i].startsWith("● ")) {
                SpannableString selected = new SpannableString(labels[i]);
                selected.setSpan(new ForegroundColorSpan(context.getColor(R.color.mbox_accent)),
                        0, 1, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
                result[i] = selected;
            } else result[i] = labels[i];
        }
        return result;
    }
    private ProfilePickerLabels() {}
}
