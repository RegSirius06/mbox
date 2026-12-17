from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "android/app/src"
JAVA = SRC / "main/java/io/mbox/android"


def test_single_android_release():
    for path in ("android/app/build.gradle", "android/tools/build-debug.sh",
                 "tools/build-release-apk.sh", ".github/workflows/ci.yml"):
        code = (ROOT / path).read_text()
        for flag in ("mboxDiagnostics", "MBOX_DIAGNOSTICS", "dist/diagnostics", "check-diagnostics-apk"):
            assert flag not in code, path
    for name in ("DiagnosticsPage.java", "UdpLabProbe.java", "UpdateTest.java"):
        assert not list(SRC.rglob(name))
    assert list(SRC.rglob("SupportDetails.java")) == [JAVA / "SupportDetails.java"]
    details = (JAVA / "SupportDetails.java").read_text()
    for label in ("Channel importance=", "Notifications allowed=", "Last probe RTT=", "VPN notification posted="):
        assert label in details
    for token in ("new Thread(", "AlertDialog", "NEXT_TEST", "diagnosticsSnapshot", "openConnection("):
        assert token not in details
    for path in ("tools/build-release-apk.sh", ".github/workflows/ci.yml"):
        code = (ROOT / path).read_text()
        assert ":app:lintRelease" in code and "check-unsigned-apk.py" in code


def test_android_legacy_entry_points_have_platform_alternatives():
    activity = ET.parse(SRC / "main/AndroidManifest.xml").find("application/activity")
    assert activity.get("{http://schemas.android.com/apk/res/android}enableOnBackInvokedCallback") == "true"
    main = (JAVA / "MainActivity.java").read_text()
    assert main.index("SDK_INT >= 33") < main.index("registerOnBackInvokedCallback(")
    assert "PRIORITY_DEFAULT, this::handleBack" in main
    assert "public void onBackPressed() { handleBack(); }" in main
    tile = (JAVA / "MBoxTileService.java").read_text()
    assert tile.index("SDK_INT >= 34") < tile.index("startActivityAndCollapse(pending)")
    assert "startActivityAndCollapse(pending);\n        } else {\n            startActivityAndCollapse(intent);" in tile


def test_system_exempted_is_only_for_the_vpn():
    root = ET.parse(SRC / "main/AndroidManifest.xml").getroot()
    ns = "{http://schemas.android.com/apk/res/android}"
    perms = {e.get(ns + "name") for e in root.findall("uses-permission")}
    assert "android.permission.FOREGROUND_SERVICE_SYSTEM_EXEMPTED" in perms
    assert not any(p.endswith("_EXACT_ALARM") for p in perms)
    service, = [s for s in root.findall("application/service")
                if s.get(ns + "foregroundServiceType") == "systemExempted"]
    assert service.get(ns + "name") == ".MBoxVpnService"
    assert service.get(ns + "permission") == "android.permission.BIND_VPN_SERVICE"
    assert any(a.get(ns + "name") == "android.net.VpnService"
               for a in service.findall("intent-filter/action"))
    for name in ("MainActivity.java", "MBoxTileService.java"):
        assert "VpnService.prepare(this)" in (JAVA / name).read_text()
    assert "ServiceInfo.FOREGROUND_SERVICE_TYPE_SYSTEM_EXEMPTED" in (JAVA / "MBoxVpnService.java").read_text()
