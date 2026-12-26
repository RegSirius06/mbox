"""Check configuration vocabulary and the safe Caddy diagnostics."""
import json
from pathlib import Path
import runpy
import subprocess
from unittest.mock import patch

import pytest

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
admin = runpy.run_path(str(TOOLS / 'mbox-admin/mbox_admin.py'))


def test_config_labels_cover_cli_defaults():
    ctl = runpy.run_path(str(TOOLS / 'mboxctl/mboxctl.py'))
    html = (TOOLS / 'mbox-admin/index.html').read_text()
    labels, _ = json.JSONDecoder().raw_decode(html.split('const cfgNames=', 1)[1])
    keys = set('listen upstream base_path public_url origin_url aptcp_buffer_bytes '
               'server_private_key server_public_key origin_hmac_secret credential_dir '
               'credential_reload_socket enable_udp enable_udp_lab max_slots max_body_bytes runtime_dir'.split())
    for section in ('DEFAULT_CAMO','DEFAULT_LIMITS','DEFAULT_QUIC','DEFAULT_AUTH','DEFAULT_COVER'):
        keys.update(ctl[section])
    for key in keys:
        ru, en = labels[key]
        assert ru and en and key not in (ru, en)


@pytest.mark.parametrize('key,marker,hint', [
    ('check-caddy','shared route installed','Общий Caddy'),
    ('check-caddy','run mboxctl site set first','Сайт VPS'),
    ('check-caddy','unknown failure','mboxctl site caddy'),
    ('shared-check','Overlap with an existing route','пересекаются'),
    ('shared-check','Expected existing file server fallback','файловый сервер'),
    ('shared-check','unknown failure','mboxctl site caddy --shared'),
])
def test_check_diagnostics_keep_stderr_private(key, marker, hint):
    proc = subprocess.CompletedProcess([], 1, 'SECRET', 'ERROR: '+marker+' SECRET')
    with patch.object(subprocess, 'run', return_value=proc) as run:
        with pytest.raises(admin['OperationFailure']) as exc:
            admin['run_operation']('/usr/local/bin/mboxctl', {'key':key})
    assert hint in str(exc.value)
    assert 'SECRET' not in str(exc.value)
    argv = run.call_args.args[0]
    assert argv[argv.index('site'):] == ['site','caddy'] + (['--shared'] if key=='shared-check' else [])
