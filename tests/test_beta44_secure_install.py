from pathlib import Path
import subprocess
ROOT = Path(__file__).resolve().parents[1]


def test_new_install_has_only_mandatory_authenticated_control():
    code = (ROOT/'tools/mboxctl/mboxctl.py').read_text()
    assert '"require_authenticated_control": "true"' in code
    assert '"accept_legacy_client_ids": "true"' not in code
    assert '"accept_legacy_empty_open": "false"' not in code


def test_install_wizard_has_no_legacy_auth_options():
    code = (ROOT/'install.sh').read_text()
    assert 'New server installation' in code
    for legacy in ('LEGACY_IDS_MODE', 'LEGACY_EMPTY_MODE', 'LEGACY_CONTROL_MODE',
                   'Customize compatibility?', 'ALLOW-UNSIGNED'):
        assert legacy not in code


def test_install_legacy_flags_are_rejected():
    for flag in ('--legacy-unsigned-control=on','--legacy-empty-open=on','--legacy-client-ids=on'):
        result = subprocess.run(['bash',str(ROOT/'install.sh'),'--check',flag],
                                cwd=ROOT,capture_output=True,text=True,input='')
        assert result.returncode == 2
        assert 'Unknown argument: '+flag in result.stderr


def test_install_bash_syntax():
    subprocess.run(['bash','-n',str(ROOT/'install.sh')],check=True)
