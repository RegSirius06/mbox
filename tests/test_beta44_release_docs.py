"""Current RC3 release docs must describe shipping code and open risks."""
from pathlib import Path
import importlib.util

ROOT=Path(__file__).resolve().parents[1]

def test_current_docs_gate():
    spec=importlib.util.spec_from_file_location('beta44_docs',ROOT/'tools/check-release-docs.py')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.check()==0

def test_compatibility_and_risks_in_both_languages():
    for lang in ('','ru.'):
        root=(ROOT/f'README.{lang}md').read_text()
        notes=(ROOT/f'RELEASE_NOTES.{lang}md').read_text()
        assert 'MBD2' in root and 'MBD1' in root
        assert 'v1' in root and 'v2' in root
        assert ('v1 is no longer served' in root or
                'v1 больше не выдаются' in root)
        assert 'DATAGRAM' in root and 'STREAMS' in root
        assert 'REG.RU' in notes and ('CPU' in notes)
        assert '1.0.0-rc.3' in notes

def test_current_guide_pairs():
    for lang in ('', 'ru/'):
        for name in ('FIRST_SERVER', 'FIRST_CONNECTION', 'LEAN', 'PERIODS', 'COMPATIBILITY'):
            assert (ROOT/f'docs/{lang}{name}.md').is_file()
    assert not list((ROOT/'docs').rglob('BETA*.md'))
