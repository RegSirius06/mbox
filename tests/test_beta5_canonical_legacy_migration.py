"""Legacy beta.4 config migration without supporting its wire protocol."""
import importlib.util
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('mboxctl_migration',ROOT/'tools/mboxctl/mboxctl.py')
mboxctl=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mboxctl)


def test_migrated_auth_settings_are_strict_without_overwriting_other_config(tmp_path,monkeypatch):
    cfg=tmp_path/'mbox.conf'
    cfg.write_text('[server]\nlisten=127.0.0.1:18888\n[auth]\naccept_legacy_client_ids=true\naccept_legacy_empty_open=false\nrequire_authenticated_control=true\n[custom]\nfeature=keep\n')
    monkeypatch.setattr(mboxctl,'CONF',cfg)
    cp=mboxctl.load_conf()
    assert cp['custom']['feature']=='keep'
    assert cp['server']['listen']=='127.0.0.1:18888'
    assert cp['auth']=={'require_authenticated_control':'true'}
    monkeypatch.setattr(mboxctl,'mkdirs',lambda:None)
    mboxctl.save_conf(cp)
    again=mboxctl.load_conf()
    assert again['auth']=={'require_authenticated_control':'true'}
    assert 'accept_legacy' not in cfg.read_text()


def test_unsafe_existing_config_refuses_migration(tmp_path,monkeypatch):
    cfg=tmp_path/'mbox.conf';cfg.write_text('[auth]\naccept_legacy_empty_open=true\nrequire_authenticated_control=true\n')
    monkeypatch.setattr(mboxctl,'CONF',cfg)
    before=cfg.read_bytes()
    with pytest.raises(SystemExit):mboxctl.load_conf()
    assert cfg.read_bytes()==before


def test_credential_handle_does_not_emit_old_identity():
    assert 'legacy_id' not in mboxctl.credential_object.__code__.co_consts
