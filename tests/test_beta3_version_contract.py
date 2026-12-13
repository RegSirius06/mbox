"""The distributed Android version and tooling must agree for staged updates."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_rc2_version_matches_android_and_mboxctl():
    version = (ROOT / 'VERSION').read_text().strip()
    assert version == '1.0.0-rc.2'
    gradle = (ROOT / 'android/app/build.gradle').read_text()
    assert re.search(r"\bversionName\s+'1\.0\.0-rc\.2'", gradle)
    assert re.search(r'\bversionCode\s+16\b', gradle)
    cli = (ROOT / 'tools/mboxctl/mboxctl.py').read_text()
    assert 'mboxctl 1.0.0-rc.2' in cli
    assert 'rc.1' not in cli
    build = (ROOT / 'tools/build-release-apk.sh').read_text()
    assert '1.0.0-rc.2' in build and 'rc.1' not in build
    gate = (ROOT / 'tools/check-production-apk.sh').read_text()
    assert "versionCode='16' versionName='1.0.0-rc.2'" in gate
    admin = (ROOT / 'tools/mbox-admin/index.html').read_text()
    assert 'CONTROL CENTER · rc.2' in admin
