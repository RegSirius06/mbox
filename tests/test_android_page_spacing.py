"""Source-layout regression guards; physical UI verification requires Android."""
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "android/app/src/main/java/io/mbox/android/MainActivity.java"


def test_activity_pages_respect_android_edge_to_edge_insets():
    src = SOURCE.read_text()
    assert src.count("showScrollPage(scroll);") == 2
    assert src.count("setContentView(scroll);") == 1
    helper = src.split("private void showScrollPage(ScrollView scroll)", 1)[1].split("void addPageAction", 1)[0]
    for token in ("Build.VERSION.SDK_INT >= 35", "setOnApplyWindowInsetsListener",
                  "WindowInsets.Type.systemBars()", "WindowInsets.Type.displayCutout()",
                  "WindowInsets.Type.ime()", "view.setPadding(safe.left, safe.top, safe.right, safe.bottom)"):
        assert token in helper
    assert helper.index("setContentView(scroll);") < helper.index("scroll.requestApplyInsets();")
    assert "getPadding" not in helper  # repeated inset dispatch is idempotent


def test_traffic_uses_standard_page_and_padding():
    src = SOURCE.read_text()
    page = src.split("LinearLayout openPage(", 1)[1].split("private void showScrollPage(", 1)[0]
    assert "Page.DIAGNOSTICS" not in src
    assert "content.setPadding(dp(22), dp(18), dp(22), dp(30))" in page
    assert "lead.setPadding(0, dp(10), 0, dp(26))" in page
    traffic = SOURCE.with_name("TrafficPage.java").read_text()
    assert "a.openPage(" in traffic and "MainActivity.Page.TRAFFIC" in traffic
    assert "a.dp(12)" in traffic and "a.dp(8)" in traffic
    assert "R.color.mbox_text" in traffic and "R.color.mbox_accent" in traffic
