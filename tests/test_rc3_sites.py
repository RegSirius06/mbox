import importlib.util
import json
from pathlib import Path
import runpy
import subprocess
import sys
import pytest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('sites_cli', ROOT/'tools/mboxctl/mboxctl.py')
ctl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ctl)
site = ctl.site_module()
caddy = runpy.run_path(str(site.caddy))


@pytest.fixture
def dirs(tmp_path):
    web, private = tmp_path/'www', tmp_path/'private'
    web.mkdir()
    private.mkdir(mode=0o700)
    for name in ('.htaccess', 'relay.fcgi', 'relay.json', 'custom.html'):
        (web/name).write_bytes(b'unchanged')
    return web, private


@pytest.mark.parametrize('name', site.THEMES)
def test_static_site(name, dirs):
    web, private = dirs
    files = site.render(site.archive, name, 'vps.example')
    for key in ('robots.txt', 'sitemap.xml'):
        assert b'https://vps.example/' in files[key] and b'DOMAIN' not in files[key]
    assert set('/'+k for k in files) <= set(caddy['SITE_ROUTE'].split())
    site.publish(web, private, name, files, False)
    assert not list(private.iterdir()) and not (web/'index.html').exists()
    site.publish(web, private, name, files, True)
    site.publish(web, private, name, files, True)
    assert all((web/n).read_bytes() == data for n, data in files.items())
    other = 'nebosvod' if name != 'nebosvod' else 'pigment'
    second = site.render(site.archive, other, 'vps.example')
    site.publish(web, private, other, second, True)
    assert all(not (web/n).exists() for n in files.keys()-second.keys())
    site.publish(web, private, None, {}, True, True)
    assert site.state(private)['theme'] == name
    assert all((web/n).read_bytes() == data for n, data in files.items())
    assert all(not (web/n).exists() for n in second.keys()-files.keys())
    for name in ('.htaccess', 'relay.fcgi', 'relay.json', 'custom.html'):
        assert (web/name).read_bytes() == b'unchanged'


def test_relay_ssh_payload_and_restore(dirs, monkeypatch):
    web, private = dirs
    cfg = dict(base_path='/edge', origin_url='https://vps.example', public_url='https://front.example/edge')
    (web/'relay.json').write_text(json.dumps(dict(target=cfg['origin_url'],allowed_prefixes=['/edge/api/v1/'])))
    for n in site.LEGACY:
        (web/n).write_bytes((ROOT/'deploy/regru/site'/n).read_bytes())
        (web/n).chmod(0o600)
    monkeypatch.setattr(ctl, 'load_conf', lambda: {'server':cfg})
    monkeypatch.setattr(ctl, '_relay_profile_paths', lambda args: ('host', str(web), str(private)))
    checks = []
    monkeypatch.setattr(ctl, '_relay_wait_public_health', lambda: checks.append(1))

    def shell(host, source, argv, data):
        assert host == 'host'
        return subprocess.run([sys.executable, '-c', source, *argv], input=data,
                              check=True, stdout=subprocess.PIPE).stdout.decode()
    monkeypatch.setattr(ctl, '_relay_ssh_call', shell)
    def run(*argv):
        args = ctl.make_parser().parse_args(['site', *argv])
        args.func(args)
    run('relay','pulse')
    assert not checks and not (web/'app.js').exists()
    run('relay','pulse','--apply')
    assert (web/'app.js').is_file() and 'front.example' in (web/'sitemap.xml').read_text()
    run('relay-rollback','--apply')
    assert len(checks) == 4 and not (web/'app.js').exists()
    for n, h in site.LEGACY.items():
        assert site.digest((web/n).read_bytes()) == h and (web/n).stat().st_mode & 0o777 == 0o600


def test_reject_custom_changes_symlinks_and_traversal(dirs):
    web, private = dirs
    files = site.render(site.archive, 'nebosvod', 'site.example')
    for path in ('../escape', 'sky/../x.js', 'relay.fcgi', '.htaccess', 'nested/x.js'):
        with pytest.raises(ValueError):
            site.safe_name(path)
    (web/'sky').symlink_to(private)
    with pytest.raises(ValueError):
        site.publish(web, private, 'nebosvod', files, True)
    (web/'sky').unlink()
    (web/'index.html').write_bytes(b'custom')
    with pytest.raises(ValueError):
        site.publish(web, private, 'nebosvod', files, True)
    assert (web/'index.html').read_bytes() == b'custom'
    (web/'index.html').unlink()
    site.publish(web, private, 'nebosvod', files, True)
    (web/'index.html').write_bytes(b'modified')
    with pytest.raises(ValueError):
        site.publish(web, private, None, {}, True, True)
    assert (web/'index.html').read_bytes() == b'modified'


def test_interrupted_publish(dirs, monkeypatch):
    web, private = dirs
    first = site.render(site.archive, 'pulse', 'vps.example')
    site.publish(web, private, 'pulse', first, True)
    old_write = site.write
    def fail(path, data, mode):
        if path.name == 'coast.webp':
            raise OSError('staging failed')
        old_write(path, data, mode)
    monkeypatch.setattr(site, 'write', fail)
    with pytest.raises(OSError):
        site.publish(web, private, 'pigment', site.render(site.archive,'pigment','vps.example'), True)
    assert all((web/n).read_bytes() == data for n,data in first.items())
    assert site.state(private)['theme'] == 'pulse'


def test_caddy_only_inside_origin_block():
    text = 'front.example {\n file_server\n}\nvps.example {\n' + caddy['ROUTE'] + ' reverse_proxy @api 127.0.0.1:8000\n}\n'
    result = caddy['edit_caddy'](text, 'vps.example', True)
    assert result.replace(caddy['SITE_ROUTE'], '') == text
    assert result.index(caddy['SITE_ROUTE']) > result.index('vps.example')
    for bad in (text+text, 'vps.example {\n file_server\n}\n'):
        with pytest.raises(ValueError):
            caddy['edit_caddy'](bad, 'vps.example', True)


def test_cover_simulation_budget(monkeypatch, capsys):
    monkeypatch.setattr(ctl, 'load_conf', lambda: {'cover':dict(ctl.DEFAULT_COVER, max_requests_per_hour='5',
        start_grace_min_ms='1000', start_grace_max_ms='2000', burst_weight='10000')})
    monkeypatch.setattr(ctl, 'validate_config', lambda cp: None)
    ctl.cover_simulate(ctl.make_parser().parse_args(['cover','simulate','--hours','1','--seed','5']))
    assert 'estimated_requests=5\n' in capsys.readouterr().out


@pytest.mark.parametrize('production', [True, False])
def test_new_origin_cover_default(monkeypatch, tmp_path, production):
    monkeypatch.setattr(ctl, 'require_root', lambda: None)
    if not production:
        monkeypatch.setattr(ctl, 'ETC', tmp_path)
    for name in ('CONF','RUNTIME','DB'):
        monkeypatch.setattr(ctl, name, tmp_path/name)
    class StopBeforeWrite(Exception):
        pass
    def inspect(cp):
        assert cp.getboolean('cover', 'enabled') is production
        assert ctl.DEFAULT_COVER['enabled'] == 'false'
        raise StopBeforeWrite()
    monkeypatch.setattr(ctl, 'save_conf', inspect)
    args = ctl.make_parser().parse_args(['init','--public-url','https://front.example',
        '--origin-url','https://vps.example','--first-user','test-user'])
    with pytest.raises(StopBeforeWrite):
        ctl.init_cmd(args)


def test_wrong_profile_never_writes(dirs):
    web, private = dirs
    (web/'relay.json').write_text('{"target":"https://other.example"}')
    payload = json.dumps(dict(origin='https://vps.example', prefix='/edge/api/v1/'))
    proc = subprocess.run([sys.executable,'-c',Path(site.__file__).read_text()+'\nremote()',
                           str(web),str(private)], input=payload, text=True, capture_output=True)
    assert proc.returncode and 'mismatch' in proc.stderr and not list(private.iterdir())


def test_public_check_identifies_theme_and_rejects_catch_all(monkeypatch, capsys):
    from types import SimpleNamespace
    files = site.render(site.archive, 'takt', 'front.example')
    def curl(argv, **kwargs):
        assert argv[-1].startswith('https://front.example/') and '/edge' not in argv[-1]
        name = argv[-1].split('/')[-1] or 'index.html'
        return SimpleNamespace(returncode=0, stdout=files[name]+b'200')
    monkeypatch.setattr(ctl.subprocess, 'run', curl)
    server = {'public_url':'https://front.example/edge'}
    ctl.verify_public_site(site, server, 'relay')
    assert 'PUBLIC_SITE_OK relay takt' in capsys.readouterr().out
    files['app.js'] = files['index.html']
    with pytest.raises(SystemExit):
        ctl.verify_public_site(site, server, 'relay')


def test_custom_publish_and_revert(dirs,tmp_path):
    web,private=dirs
    src=tmp_path/'my-site'
    (src/'assets').mkdir(parents=True)
    (src/'index.html').write_bytes(b'<title>Custom</title>')
    (src/'assets'/'logo-3.svg').write_bytes(b'<svg/>')
    site.publish(web,private,'custom',site.import_site(src),True)
    site.publish(web,private,'pulse',site.render(site.archive,'pulse','vps.example'),True)
    assert not (web/'assets/logo-3.svg').exists()
    site.publish(web,private,None,{},True,True)
    assert (web/'assets/logo-3.svg').read_bytes()==b'<svg/>'
    for name in ['.env','api.php','config.json','secret.key']:
        (src/name).write_bytes(b'bad')
        with pytest.raises(ValueError):
            site.import_site(src)
        (src/name).unlink()
    (src/'example.js').symlink_to(src/'index.html')
    with pytest.raises(ValueError):
        site.import_site(src)


@pytest.mark.parametrize('kind',['nginx','caddy'])
def test_preserve_other_routes(kind):
    merge=runpy.run_path(str(ROOT/'tools/mbox-web.py'))['merge']
    original=('server {\n listen 443 ssl;\n server_name vps.example;\n location /ws { proxy_pass http://127.0.0.1:8800; }\n}\n'
              if kind=='nginx' else 'vps.example {\n reverse_proxy /ws 127.0.0.1:8800\n}\n')
    opts=kind,'vps.example','/edge/a','127.0.0.1:9000'
    keep=merge(original,*opts,'')
    assert '/srv/mbox-site' not in keep and '/edge/a/health' in keep
    route=caddy['SITE_ROUTE']
    updated=merge(keep,*opts,route)
    assert '/srv/mbox-site' in updated and '/ws' in updated
    assert merge(updated,*opts,route)==updated
    with pytest.raises(ValueError):
        merge(updated.replace('9000','9001'),*opts,route)
    with pytest.raises(ValueError):
        merge(original+original,*opts,route)
