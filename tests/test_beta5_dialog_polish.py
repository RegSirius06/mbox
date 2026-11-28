"""MBox in-app dialogs: native notification behavior must remain untouched."""
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "android/app/src/main/res"
ANDROID = "{http://schemas.android.com/apk/res/android}"


def test_both_themes_use_the_same_mbox_dialog_surfaces_and_buttons():
    for folder in ("values", "values-night"):
        doc = ET.parse(RES / folder / "styles.xml").getroot()
        styles = {e.attrib["name"]: e for e in doc.findall("style")}
        assert {"MBoxDialog", "MBoxDialogPrimaryButton", "MBoxDialogSecondaryButton",
                "MBoxDialogNeutralButton"} <= styles.keys()
        d = {x.attrib["name"]: x.text for x in styles["MBoxDialog"].findall("item")}
        assert d["android:windowBackground"] == "@drawable/mbox_dialog_surface"
        assert d["android:buttonBarPositiveButtonStyle"] == "@style/MBoxDialogPrimaryButton"
        assert d["android:buttonBarNegativeButtonStyle"] == "@style/MBoxDialogSecondaryButton"
        assert d["android:buttonBarNeutralButtonStyle"] == "@style/MBoxDialogNeutralButton"
        assert d["android:dialogCornerRadius"] == "24dp"
        primary = {x.attrib["name"]: x.text for x in styles["MBoxDialogPrimaryButton"].findall("item")}
        assert primary["android:background"] == "@drawable/mbox_dialog_primary"
        assert primary["android:textAllCaps"] == "false"


def test_drawable_contrast_is_from_existing_day_night_palette():
    for filename in ("mbox_dialog_primary.xml", "mbox_dialog_surface.xml"):
        document = ET.parse(RES / "drawable" / filename)
        assert document.getroot().tag in {"shape", "ripple"}
        for resource in document.getroot().iter():
            for key, value in resource.attrib.items():
                if key in (ANDROID + "color",) and value.startswith("@color/"):
                    name = value.split("/", 1)[1]
                    for folder in ("values", "values-night"):
                        colors = ET.parse(RES / folder / "colors.xml").getroot()
                        assert colors.find("color[@name='%s']" % name) is not None


def test_existing_dialogs_stay_native_and_system_notifications_unchanged():
    main = (ROOT / "android/app/src/main/java/io/mbox/android/MainActivity.java").read_text()
    settings = (ROOT / "android/app/src/main/java/io/mbox/android/TransportSettings.java").read_text()
    assert "new AlertDialog.Builder(this, R.style.MBoxDialog)" in main
    assert "new AlertDialog.Builder(a, R.style.MBoxDialog)" in settings
    assert 'android.app.AlertDialog' in main and 'android.app.AlertDialog' in settings
