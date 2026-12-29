from pathlib import Path
import importlib.util

ROOT=Path(__file__).resolve().parents[1]

def test_current_version_is_stable_everywhere():
    assert (ROOT/'VERSION').read_text().strip()=='1.0.1'
    gradle=(ROOT/'android/app/build.gradle').read_text()
    assert "versionCode 19" in gradle and "versionName '1.0.1'" in gradle
    assert "versionCode 11" not in gradle
    assert "mboxctl 1.0.1" in (ROOT/'tools/mboxctl/mboxctl.py').read_text()
    assert '[[ "$source_version" == "1.0.1" ]]' in (ROOT/'install.sh').read_text()
    sign=(ROOT/'tools/build-release-apk.sh').read_text()
    assert 'VERSION="$(cat "$ROOT/VERSION")"' in sign
    assert 'MBOX_RELEASE_SIGNER_SHA256' in sign
    gate=(ROOT/'tools/check-production-apk.sh').read_text()
    assert "versionCode='19' versionName='1.0.1'" in gate
    assert "versionCode='11'" not in gate

def test_stable_release_docs_and_version_gate():
    for p in ('CHANGELOG.md','CHANGELOG.ru.md'):
        assert (ROOT/p).is_file()
        headings = [line for line in (ROOT/p).read_text().splitlines() if line.startswith('## ')]
        assert headings[:2] == ['## 1.0.1', '## 1.0.0']
    spec=importlib.util.spec_from_file_location('release_docs',ROOT/'tools/check-release-docs.py')
    obj=importlib.util.module_from_spec(spec);spec.loader.exec_module(obj)
    assert obj.check()==0
