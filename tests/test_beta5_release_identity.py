from pathlib import Path
import importlib.util

ROOT=Path(__file__).resolve().parents[1]

def test_current_version_is_beta5_everywhere():
    assert (ROOT/'VERSION').read_text().strip()=='1.0.0-beta.5.1'
    gradle=(ROOT/'android/app/build.gradle').read_text()
    assert "versionCode 13" in gradle and "versionName '1.0.0-beta.5.1'" in gradle
    assert "versionCode 11" not in gradle
    assert "mboxctl 1.0.0-beta.5.1" in (ROOT/'tools/mboxctl/mboxctl.py').read_text()
    assert '[[ "$source_version" == "1.0.0-beta.5.1" ]]' in (ROOT/'install.sh').read_text()
    sign=(ROOT/'tools/build-release-apk.sh').read_text()
    assert 'VERSION="$(cat "$ROOT/VERSION")"' in sign
    assert 'MBOX_RELEASE_SIGNER_SHA256' in sign
    gate=(ROOT/'tools/check-production-apk.sh').read_text()
    assert "versionCode='13' versionName='1.0.0-beta.5.1'" in gate
    assert "versionCode='11'" not in gate

def test_release_docs_are_marked_as_unpublished_and_gated():
    for p in ('docs/BETA5_STATUS.md','docs/ru/BETA5_STATUS.md'):
        assert (ROOT/p).is_file()
        assert 'NOT published' in (ROOT/p).read_text() or 'НЕ опубликован' in (ROOT/p).read_text()
    spec=importlib.util.spec_from_file_location('release_docs',ROOT/'tools/check-release-docs.py')
    obj=importlib.util.module_from_spec(spec);spec.loader.exec_module(obj)
    assert obj.check()==0
