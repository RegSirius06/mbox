"""Pure Java release policy plus source safety contracts; real Android install still required."""
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'


def test_release_selection_and_redirect_hosts(tmp_path):
    subprocess.run(['javac', '--release', '17', '-d', str(tmp_path),
                    str(JAVA/'ReleaseVersion.java'), str(ROOT/'tests/ReleaseVersionHarness.java')],
                   check=True, timeout=30)
    result = subprocess.run(['java', '-cp', str(tmp_path), 'io.mbox.android.ReleaseVersionHarness'],
                            check=True, capture_output=True, text=True, timeout=10)
    assert 'ReleaseVersion OK' in result.stdout


def test_download_bound_to_physical_network_and_install_checks():
    source = (JAVA/'UpdateDownload.java').read_text()
    assert 'network.openConnection(url, Proxy.NO_PROXY)' in source
    assert 'setInstanceFollowRedirects(false)' in source
    assert '!ReleaseVersion.allowedDownload(url)' in source
    assert source.count('!ReleaseUpdates.networkUsable(c, network)') >= 2
    assert 'ReleaseUpdates.updateNetwork(app)' in source
    assert 'MBoxVpnService.State.CONNECTED' not in source
    assert 'if (!offer.digest.isEmpty())' not in source
    assert 'offer = ReleaseUpdates.available(context)' in source
    assert 'offer.downloadable()' in source
    assert 'received + n > offer.size' in source
    assert 'received != offer.size' in source
    assert 'DEADLINE_MS' in source and 'setReadTimeout(15_000)' in source
    assert 'offer.digest.equalsIgnoreCase' in source
    assert 'PackageManager.GET_SIGNING_CERTIFICATES' in source
    assert 'candidate.getLongVersionCode() > installed.getLongVersionCode()' in source
    assert 'if (!upgrade && !diagnostic) throw new SecurityException' in source
    assert 'ReleaseVersion.newer(candidate.versionName, installed.versionName)' in source
    assert 'c.getPackageName().equals(candidate.packageName)' in source
    assert 'a.length != 1 || b.length != 1 || !a[0].equals(b[0])' in source
    assert 'if (!verify(app, tmp, offer.tag, diagnostic))' in source
    assert 'canRequestPackageInstalls()' in source
    assert 'Intent.FLAG_GRANT_READ_URI_PERMISSION' in source
    assert 'ACTION_MANAGE_UNKNOWN_APP_SOURCES' in source
    assert 'a.startActivity(intent)' in source
    assert 'Runtime.getRuntime()' not in source


def test_private_apk_provider_and_modal_update():
    manifest = ET.parse(ROOT/'android/app/src/main/AndroidManifest.xml').getroot()
    ns = '{http://schemas.android.com/apk/res/android}'
    provider = next(p for p in manifest.findall('application/provider') if p.get(ns+'name') == '.UpdateApkProvider')
    assert provider.get(ns+'exported') == 'false'
    assert provider.get(ns+'grantUriPermissions') == 'true'
    assert provider.get(ns+'authorities') == '${applicationId}.update'
    assert any(p.get(ns+'name') == 'android.permission.REQUEST_INSTALL_PACKAGES' for p in manifest.findall('uses-permission'))
    p = (JAVA/'UpdateApkProvider.java').read_text()
    assert 'uri(c).equals(uri)' in p and 'MODE_READ_ONLY' in p
    assert '!"r".equals(mode)' in p
    assert 'new File(' not in p
    release = (JAVA/'ReleaseUpdates.java').read_text()
    assert 'API + "/latest"' in release
    assert 'ReleaseVersion.choose' in release
    assert 'getBoolean("include_beta", false)' in release
    assert 'store(e, false' in release and 'store(e, true' in release
    assert 'last_notified' not in release
    assert 'result.asset().equals(asset.optString("name"))' in release
    assert 'result.url().equals(asset.optString("browser_download_url"))' in release
    assert 'MAX_APK = 128L * 1024 * 1024' in release
    panel = (JAVA/'UpdatePanel.java').read_text()
    assert 'UpdateDownload.start(activity, offer)' in panel
    assert 'UpdateDownload.install(activity, offer)' in panel
    assert 'progress.setProgress(pct)' in panel
    assert 'UpdateDownload.cancel()' in panel
    assert 'State.CONNECTED' not in panel
    assert 'MBoxVpnService.updateLockdownEnabled()' in panel
    assert 'R.drawable.mbox_dialog_primary' in panel
    assert 'setBackground(bg)' not in panel.split('static void addBetaToggle(', 1)[0]
    assert 'new Thread(' not in panel


def test_update_dialog_is_transient_and_reopens_on_next_foreground_visit():
    main = (JAVA/'MainActivity.java').read_text()
    panel = (JAVA/'UpdatePanel.java').read_text()
    assert 'root.addView(updatePanel' not in main
    assert 'new UpdatePanel(this)' not in main
    assert 'protected void onStart() { super.onStart(); MBoxEventLog.event(this, "APP_FOREGROUND"); updates.start(); }' in main
    assert 'protected void onStop() { updates.stop(); MBoxEventLog.event(this, "APP_BACKGROUND"); super.onStop(); }' in main
    assert 'if (currentPage == Page.HOME) updates.refresh();' in main
    assert 'new AlertDialog.Builder(activity, R.style.MBoxDialog)' in panel
    assert '.setView(panel)' in panel and '.setNegativeButton(' in panel
    assert 'tag.equals(shownTag)' in panel and '!activity.hasWindowFocus()' in panel
    assert 'void start() { started = true; shownTag = ""; testFinished = false; }' in panel
    assert 'if (dialog != null) dialog.dismiss();' in panel
    assert 'next.setOnDismissListener' in panel
