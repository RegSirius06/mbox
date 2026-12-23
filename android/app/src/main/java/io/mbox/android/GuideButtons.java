package io.mbox.android;

import android.widget.Button;
import android.widget.LinearLayout;

/** Distribute spare width only after measuring each translated label at the current font scale. */
final class GuideButtons extends LinearLayout {
    private final int gap;

    static void add(MainActivity a, LinearLayout card, Button... buttons) {
        LayoutParams params = new LayoutParams(-1, -2);
        params.topMargin = a.dp(14);
        card.addView(new GuideButtons(a, buttons), params);
    }

    private GuideButtons(MainActivity a, Button[] buttons) {
        super(a);
        gap = a.dp(8);
        for (Button button : buttons) {
            button.setMinWidth(0);
            button.setMinimumWidth(0);
            button.setPadding(gap, a.dp(6), gap, a.dp(6));
            MainActivity.animatePress(button);
            addView(button, new LayoutParams(-2, -2));
        }
    }

    @Override protected void onMeasure(int widthSpec, int heightSpec) {
        int needed = gap * (getChildCount() - 1);
        for (int i = 0; i < getChildCount(); i++) {
            getChildAt(i).measure(0, 0);
            needed += getChildAt(i).getMeasuredWidth();
        }
        boolean stack = MeasureSpec.getMode(widthSpec) != MeasureSpec.UNSPECIFIED
                && needed > MeasureSpec.getSize(widthSpec);
        setOrientation(stack ? VERTICAL : HORIZONTAL);
        for (int i = 0; i < getChildCount(); i++) {
            LayoutParams params = (LayoutParams)getChildAt(i).getLayoutParams();
            params.width = stack ? -1 : getChildAt(i).getMeasuredWidth();
            params.weight = stack ? 0f : 1f;
            params.topMargin = stack && i > 0 ? gap : 0;
            params.leftMargin = !stack && i > 0 ? gap : 0;
        }
        super.onMeasure(widthSpec, heightSpec);
    }
}
