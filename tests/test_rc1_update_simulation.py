from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "android/app/src/main/java/io/mbox/android"


def source(name):
    return (ROOT / name).read_text()


def test_one_shot_release_selection():
    updates = (ROOT.parents[4] / "diagnostics/java/io/mbox/android/UpdateTest.java").read_text()
    release = source("ReleaseUpdates.java")
    assert '.putString(NEXT_TEST, visible.get(index).tag).commit()' in updates
    assert 'a.finishAndRemoveTask()' in updates
    assert updates.index('.remove(NEXT_TEST).commit()') < updates.index('API + "/tags/" + tag')
    assert 'if (run != null) return run.offer;' in release
    assert 'if (UpdateTest.ENABLED && state == null) UpdateTest.begin(this);' in source("MainActivity.java")
    assert 'page <= 10' in updates and 'ListView' in updates and 'TextWatcher' in updates
    assert 'visible.get(index).tag' in updates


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
