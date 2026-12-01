"""Static safety contracts for a side-by-side development APK."""
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def test_distinct_lab_application_id_and_release_untouched():
    content = (ROOT / 'android/app/build.gradle').read_text()
    assert "applicationId 'io.mbox.android'" in content
    assert "applicationIdSuffix '.lab'" in content
    assert 'initWith debug' in content
    assert "matchingFallbacks = ['debug']" in content
    assert "versionName '1.0.0-beta.5.1'" in content
    assert 'release {' not in content  # original release signing path is unchanged


def test_lab_app_label_and_distinct_launcher_icon():
    path = ROOT / 'android/app/src/lab/AndroidManifest.xml'
    root = ET.parse(path).getroot()
    android = '{http://schemas.android.com/apk/res/android}'
    app = root.find('application')
    assert app.attrib[android + 'label'] == 'MBox Lab'
    # Lab inherits the original production launcher, not a custom Lab image.
    assert android + 'icon' not in app.attrib
    prod = ET.parse(ROOT / 'android/app/src/main/AndroidManifest.xml').getroot()
    assert prod.find('application').attrib[android + 'icon'] == '@mipmap/ic_launcher'
    launcher = ET.parse(ROOT / 'android/app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml').getroot()
    assert launcher.find('foreground').attrib[android + 'drawable'] == '@drawable/mbox_launcher_art'
    assert (ROOT / 'android/app/src/main/res/drawable-nodpi/mbox_launcher_art.png').is_file()
    assert not (ROOT / 'android/app/src/lab/res/drawable/ic_mbox_lab.xml').exists()


def test_profile_is_imported_by_file_picker_not_embedded():
    java = (ROOT / 'android/app/src/main/java/io/mbox/android/MainActivity.java').read_text()
    assert 'LAB_PROFILE_FILE_REQUEST' in java
    assert 'Intent.ACTION_OPEN_DOCUMENT' in java
    assert 'MAX_LAB_PROFILE_FILE = 64 * 1024' in java
    assert 'ProfileStore.parseLink(value)' in java
    # File picker must dispatch the validated link even while VPN is running.
    picker = java.split('if (request == LAB_PROFILE_FILE_REQUEST) {', 1)[1].split(
        'if (request == VPN_REQUEST', 1)[0]
    assert 'importLink(raw);' in picker
    assert 'vpnStopped()' not in picker
    # Importing during an active session must not overwrite live credentials.
    active = java.split('private void importLink(String value) {', 1)[1].split(
        'if (MBoxVpnService.getState() != MBoxVpnService.State.STOPPED) {', 1)[1].split(
        '} else {', 1)[0]
    assert 'DirectProfiles.store(this, value);' in active
    assert 'ProfileStore.commitCandidate' not in active
    assert 'getContentResolver().openInputStream(source)' in java
    assert not (ROOT / 'android/app/src/lab/assets/mbox-profile.txt').exists()


def test_lab_never_receives_production_release_prompts():
    updates = (ROOT / 'android/app/src/main/java/io/mbox/android/ReleaseUpdates.java').read_text()
    assert '"io.mbox.android.lab".equals(context.getPackageName())' in updates


def test_builder_is_side_by_side_only():
    script = (ROOT / 'android/tools/build-lab-apk.sh').read_text()
    assert ':app:assembleLab' in script
    assert 'app-lab.apk' in script
    assert 'build-release-apk.sh' not in script
    assert 'MBOX_RELEASE_KEYSTORE' not in script
    assert 'mbox://'+"'" not in script
