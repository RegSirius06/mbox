"""No root, DNS, production service or private config needed."""
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = spec_from_file_location('routes', ROOT/'tools/mbox-subscription/caddy_route.py')
c = module_from_spec(spec)
spec.loader.exec_module(c)
HOST = 'origin.example'
PATHS = c.SITE_ROUTE.splitlines()[0].split()[2:]
CONF = b"""(common) {
    root * /srv/existing
    file_server
}
origin.example:2053 {
    reverse_proxy /prior 127.0.0.1:8001
    import common
}
origin.example {
    handle /sub/* {
        reverse_proxy 127.0.0.1:18450
    }
    reverse_proxy /socket 127.0.0.1:8002
    import common
}
"""


def document():
    routes = [
        {'match':[{'path':['/socket']}], 'handle':[{'handler':'reverse_proxy'}]},
        {'handle':[{'handler':'file_server'}]},
    ]
    host = {'match':[{'host':[HOST]}], 'terminal':True,
            'handle':[{'handler':'subroute', 'routes':routes}]}
    return {'apps':{'http':{'servers':{
        'a':{'listen':[':443'], 'routes':[host]},
        'b':{'listen':[':2053'], 'routes':[deepcopy(host)]}
    }}}}


def test_only_new_static_handler_allowed(monkeypatch):
    before = document()
    after = deepcopy(before)
    extra = {'handle':[{'handler':'file_server','root':str(c.ROOT)}],
             'match':[{'path':PATHS,'method':['GET','HEAD'],'file':{'root':str(c.ROOT)},
                       'not':[{'header':{'Upgrade':['*']}}]}]}
    c.routes(after,HOST).insert(-1, extra)
    monkeypatch.setattr(c, 'adapt_files', lambda *texts: [
        deepcopy(after if c.TAG.encode() in data else before) for data in texts])
    new = c.shared_plan(CONF,HOST,PATHS,False)
    assert new != CONF and new.split(b'origin.example {')[0] == CONF.split(b'origin.example {')[0]
    assert c.shared_plan(new,HOST,PATHS,False) == new
    assert c.shared_plan(new,HOST,PATHS,True) == CONF
    with pytest.raises(RuntimeError):
        c.shared_plan(new.replace(b'method GET HEAD',b'method GET'),HOST,PATHS,True)
    after['apps']['http']['servers']['b']['listen'] = [':2054']
    with pytest.raises(RuntimeError, match='outside'):
        c.shared_plan(CONF,HOST,PATHS,False)
    c.routes(before,HOST)[0]['match'][0]['path'] = ['/sky/*']
    with pytest.raises(RuntimeError, match='Overlap'):
        c.shared_plan(CONF,HOST,PATHS,False)


def test_failed_public_check_restores_file(tmp_path, monkeypatch):
    cfg = tmp_path/'Caddyfile'
    cfg.write_bytes(CONF)
    folder = tmp_path/'backup'
    folder.mkdir()
    monkeypatch.setattr(c,'CFG',cfg)
    monkeypatch.setattr(c.tempfile,'mkdtemp',lambda **kw: str(folder))
    calls = []
    monkeypatch.setattr(c,'reload_caddy',lambda: calls.append(cfg.read_bytes()))

    def fail():
        raise SystemExit(1)  # mboxctl.die

    with pytest.raises(SystemExit):
        c.publish_shared(CONF,b'candidate',False,fail)
    assert calls == [b'candidate', CONF]
    assert cfg.read_bytes() == (folder/'Caddyfile').read_bytes() == CONF
    with pytest.raises(RuntimeError,match='Concurrent'):
        c.replace_config(b'stale',b'wrong')
    assert cfg.read_bytes() == CONF


@pytest.mark.skipif(not shutil.which('caddy'), reason='optional Caddy integration')
def test_real_import_and_two_listeners(tmp_path,monkeypatch):
    monkeypatch.setattr(c,'CFG',tmp_path/'Caddyfile')
    snippet, hosts = CONF.split(b'origin.example:2053')
    (tmp_path/'common.inc').write_bytes(snippet)
    src = b'import common.inc\norigin.example:2053'+hosts
    dst = c.shared_plan(src,HOST,PATHS,False)
    assert c.shared_plan(dst,HOST,PATHS,True) == src
    assert c.shared_plan(dst,HOST,PATHS,False) == dst
    with pytest.raises(RuntimeError, match='Overlap'):
        c.shared_plan(src.replace(b'/socket', b'/style.css'),HOST,PATHS,False)
    candidate = tmp_path/'candidate'
    candidate.write_bytes(dst)
    assert subprocess.run(['caddy','adapt','--config',str(candidate),'--adapter','caddyfile'],
                          cwd=tmp_path, capture_output=True).returncode == 0
    assert not list(tmp_path.glob('.mbox-plan-*'))


def test_adapt_cleanup_on_error(tmp_path, monkeypatch):
    monkeypatch.setattr(c, 'CFG', tmp_path/'Caddyfile')
    c.CFG.write_bytes(CONF)
    def reject(args):
        candidate = Path(args[args.index('--config')+1])
        assert candidate.parent == tmp_path and candidate != c.CFG
        assert candidate.read_bytes() == b'invalid'
        assert candidate.stat().st_mode & 0o077 == 0
        assert '--validate' in args
        raise RuntimeError('invalid configuration')
    monkeypatch.setattr(c, 'run', reject)
    with pytest.raises(RuntimeError, match='invalid configuration'):
        c.adapt_files(b'invalid', validate=True)
    assert list(tmp_path.iterdir()) == [c.CFG]
    assert c.CFG.read_bytes() == CONF



def test_normalize_only_file_server_hide_order():
    def files(*paths):
        return c.normalize_handler({'handler':'file_server', 'hide':list(paths)})
    assert files('/b','/a') == files('/a','/b')
    assert files('/a','/b') != files('/a')
    assert files('/a','/b') != files('/a','/b','/b')
    ordered = {'handler':'subroute', 'routes':[2,1], 'hide':['b','a']}
    assert c.normalize_handler(deepcopy(ordered)) == ordered
