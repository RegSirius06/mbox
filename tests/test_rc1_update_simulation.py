from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "android/app/src/main/java/io/mbox/android"


def source(name):
    return (ROOT / name).read_text()


def test_removed_one_shot_cannot_override_normal_release_selection():
    updates=source('UpdateTest.java')
    assert 'static final boolean ENABLED = false;' in updates
    assert 'static TestRun currentRun() { return null; }' in updates
    assert 'static boolean isOffer(Offer offer) { return false; }' in updates
    assert 'NEXT_TEST' not in updates and 'getSharedPreferences' not in updates
    assert 'UpdateTest.' not in source('MainActivity.java')
    assert 'if (UpdateTest.ENABLED)' in source('ReleaseUpdates.java')
    assert 'if (!ReleaseVersion.newer(tag, current(c))) return null;' in source('ReleaseUpdates.java')
    assert 'API + "/tags/"' not in updates


def test_old_apk_can_only_be_verified_not_installed():
    download = source("UpdateDownload.java")
    assert 'if (!verify(app, tmp, offer.tag, diagnostic))' in download
    assert '"test_downgrade"' in download
    assert download.index('"test_downgrade"') < download.index('tmp.renameTo(apk)')
    assert 'finally { tmp.delete(); busy.set(false); }' in download
    assert 'candidate.getLongVersionCode() > installed.getLongVersionCode()' in download
    assert 'if (!upgrade && !diagnostic) throw new SecurityException' in download
    assert '"ready".equals(s.state)' in download
    assert 'UpdateTest.endTest(offer);' in source("UpdatePanel.java")
