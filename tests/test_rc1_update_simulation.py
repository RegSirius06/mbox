from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "android/app/src/main/java/io/mbox/android"


def source(name):
    return (ROOT / name).read_text()


def test_no_simulated_release_override():
    assert not (ROOT / 'UpdateTest.java').exists()
    for name in ('MainActivity', 'ReleaseUpdates', 'UpdateDownload', 'UpdatePanel'):
        code = source(name + '.java')
        assert 'UpdateTest' not in code and 'test_downgrade' not in code
    assert 'if (!ReleaseVersion.newer(tag, current(c))) return null;' in source('ReleaseUpdates.java')


def test_only_verified_upgrades_become_installable():
    download = source('UpdateDownload.java')
    assert download.index('verify(app, tmp, offer.tag);') < download.index('tmp.renameTo(apk)')
    assert 'finally { tmp.delete(); busy.set(false); }' in download
    assert 'candidate.getLongVersionCode() > installed.getLongVersionCode()' in download
    assert 'if (!upgrade) throw new SecurityException' in download
    assert '"ready".equals(s.state)' in download
    assert 'boolean diagnostic' not in download
