#!/usr/bin/env python3
import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/'tools'/'mboxctl'/'mboxctl.py'
spec=importlib.util.spec_from_file_location('mboxctl_tested',MODULE)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_regru_ssh_path_becomes_ftp_candidates():
    got=m.ftp_remote_dir_candidates(
        '/var/www/u1234567/data/www/vpn.example.com/',
        'u1234567',
    )
    assert got == [
        '/var/www/u1234567/data/www/vpn.example.com',
        '/www/vpn.example.com',
        'www/vpn.example.com',
        '/vpn.example.com',
        'vpn.example.com',
    ]


def test_plain_ftp_path_is_preserved():
    assert m.ftp_remote_dir_candidates('/www/example.com','user') == ['/www/example.com']


def test_delete_parser_accepts_many_ids_and_yes():
    args=m.make_parser().parse_args(['user','delete','a','b','-y'])
    assert args.ids == ['a','b']
    assert args.yes is True


def test_cover_simulate_parser():
    args=m.make_parser().parse_args(['cover','simulate','--hours','12','--seed','7'])
    assert args.hours == 12.0
    assert args.seed == 7


if __name__ == '__main__':
    test_regru_ssh_path_becomes_ftp_candidates()
    test_plain_ftp_path_is_preserved()
    test_delete_parser_accepts_many_ids_and_yes()
    test_cover_simulate_parser()
    print('OK')


def test_load_conf_backfills_reliability_and_limits(tmp_path, monkeypatch):
    conf=tmp_path/'mbox.conf'
    conf.write_text('[camouflage]\ndown_max_bytes = 262144\n')
    monkeypatch.setattr(m,'CONF',conf)
    cp=m.load_conf()
    assert cp['camouflage']['up_max_bytes']=='262144'
    assert cp['limits']['global_queued_bytes']=='67108864'


def test_user_limit_parser_supports_unlimited():
    args=m.make_parser().parse_args(['user','limit','alice','--unlimited'])
    assert args.id=='alice' and args.unlimited is True


def test_user_renew_parser():
    args=m.make_parser().parse_args(['user','renew','alice','30'])
    assert args.id=='alice' and args.days==30


def test_backup_prune_parser():
    args=m.make_parser().parse_args(['backup','prune','--keep','5','--dry-run'])
    assert args.keep == 5 and args.dry_run is True


def test_runtime_status_reader(tmp_path, monkeypatch):
    status=tmp_path/'status.json'
    status.write_text('{"active_sessions":3,"clients":{"alice":2}}')
    monkeypatch.setattr(m,'RUNTIME_STATUS',status)
    got=m.read_runtime_status()
    assert got['active_sessions']==3
    assert got['clients']['alice']==2


def test_user_link_parser_network_debug():
    args=m.make_parser().parse_args(['user','link','alice','--network-debug','--egress-id','dk'])
    assert args.id=='alice' and args.network_debug is True


def test_build_app_link_keeps_profile_out_of_query(monkeypatch):
    class FakeCP(dict):
        pass
    cp={'server':{'public_url':'https://vpn.example.com/base'}}
    monkeypatch.setattr(m,'load_conf',lambda:cp)
    monkeypatch.setattr(m,'build_link',lambda uid,name=None,network_debug=False,android_http_stack='cronet',deterministic_transport=False,egress_id=None:'mbox://secret-payload#alice')
    got=m.build_app_link('alice',egress_id='dk')
    assert '?profile=' not in got
    assert '#profile=' in got


def test_user_link_parser_android_http_stack():
    args=m.make_parser().parse_args(['user','link','alice','--android-http-stack','go','--egress-id','dk'])
    assert args.android_http_stack == 'go'
    args=m.make_parser().parse_args(['user','link','alice','--egress-id','dk'])
    assert args.android_http_stack == 'cronet'


def test_user_link_parser_deterministic_transport():
    args=m.make_parser().parse_args(['user','link','alice','--deterministic-transport','--egress-id','dk'])
    assert args.deterministic_transport is True


def test_default_streams_per_session_matches_real_device_calibration():
    assert m.DEFAULT_LIMITS['max_streams_per_session'] == '128'

def test_load_conf_backfills_private_relay_runtime_and_origin_hmac(tmp_path, monkeypatch):
    conf=tmp_path/'mbox.conf'
    conf.write_text('[server]\nlisten=127.0.0.1:1\norigin_hmac_secret=/tmp/key\n[relay]\nmax_slots=4\nmax_body_bytes=2097152\n')
    monkeypatch.setattr(m,'CONF',conf)
    cp=m.load_conf()
    assert cp['relay']['runtime_dir'].startswith('/tmp/mbox-relay-')
    assert cp['server']['origin_hmac_secret']=='/tmp/key'


def test_init_parser_uses_randomized_runtime_dir_by_default():
    args=m.make_parser().parse_args(['init','--public-url','https://x.example/base','--origin-url','https://o.example','--first-user','a'])
    assert args.relay_runtime_dir is None

def test_status_client_key_matches_server_redaction():
    import hashlib
    uid='android-main'
    assert m.status_client_key(uid) == 'client#'+hashlib.sha256(uid.encode()).digest()[:6].hex()


def test_db_migrates_opaque_auth_handles(tmp_path, monkeypatch):
    monkeypatch.setattr(m,'ETC',tmp_path/'etc')
    monkeypatch.setattr(m,'STATE',tmp_path/'state')
    monkeypatch.setattr(m,'DB',tmp_path/'state'/'users.db')
    monkeypatch.setattr(m,'REGRU',tmp_path/'state'/'regru'/'current')
    con=m.db_connect()
    con.execute("INSERT INTO users(id,psk,enabled,label,note,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",('alice',b'x'*32,1,'','','now','now'))
    con.commit(); con.close()
    con=m.db_connect(); row=con.execute('SELECT auth_handle FROM users WHERE id=?',('alice',)).fetchone(); con.close()
    assert isinstance(row['auth_handle'], bytes) and len(row['auth_handle']) == 16


def test_default_auth_is_strict_and_no_legacy_switches():
    assert m.DEFAULT_AUTH == {'require_authenticated_control': 'true'}


def _credential_test_env(tmp_path, monkeypatch):
    monkeypatch.setattr(m,'ETC',tmp_path/'etc')
    monkeypatch.setattr(m,'STATE',tmp_path/'state')
    monkeypatch.setattr(m,'DB',tmp_path/'state'/'users.db')
    monkeypatch.setattr(m,'REGRU',tmp_path/'state'/'regru'/'current')
    monkeypatch.setattr(m,'CONF',tmp_path/'etc'/'mbox.conf')
    monkeypatch.setattr(m,'CREDENTIAL_DIR',tmp_path/'etc'/'credentials.d')
    monkeypatch.setattr(m,'CREDENTIAL_SOCKET',tmp_path/'run'/'credentials.sock')
    (tmp_path/'etc').mkdir(parents=True,exist_ok=True)
    cp=m.configparser.ConfigParser(interpolation=None)
    cp['server']={
        'listen':'127.0.0.1:18449','upstream':'127.0.0.1:2080','base_path':'/edge/test',
        'public_url':'https://vpn.example/edge/test','origin_url':'https://origin.example',
        'server_private_key':str(tmp_path/'etc'/'server.key'),'server_public_key':str(tmp_path/'etc'/'server.pub'),
        'origin_hmac_secret':str(tmp_path/'etc'/'origin-hmac.key'),
        'credential_dir':str(tmp_path/'etc'/'credentials.d'),
        'credential_reload_socket':str(tmp_path/'run'/'credentials.sock'),
    }
    cp['relay']={'max_slots':'4','max_body_bytes':'2097152','runtime_dir':str(tmp_path/'relay-runtime')}
    cp['camouflage']=m.DEFAULT_CAMO.copy(); cp['cover']=m.DEFAULT_COVER.copy(); cp['limits']=m.DEFAULT_LIMITS.copy(); cp['auth']=m.DEFAULT_AUTH.copy()
    m.save_conf(cp)
    return cp


def test_credential_object_uses_only_opaque_handle(tmp_path, monkeypatch):
    cp=_credential_test_env(tmp_path,monkeypatch)
    con=m.db_connect(); ts=m.now()
    con.execute("INSERT INTO users(id,auth_handle,psk,enabled,label,note,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",('alice',m.allocate_auth_handle(con),b'p'*32,1,'Alice','',ts,ts)); con.commit()
    row=con.execute('SELECT * FROM users WHERE id=?',('alice',)).fetchone(); con.close()
    obj=m.credential_object(row,cp)
    assert len(obj['auth_handle']) == 32
    assert obj['auth_handle'] != 'alice'
    assert obj['internal_id'] == 'alice'
    assert 'legacy_id' not in obj
    assert obj['psk'] == (b'p'*32).hex()


def test_sync_user_credential_does_not_rewrite_monolithic_runtime(tmp_path, monkeypatch):
    cp=_credential_test_env(tmp_path,monkeypatch)
    monkeypatch.setattr(m,'service_active',lambda:False)
    runtime=tmp_path/'etc'/'server.json'; runtime.write_text('sentinel\n')
    monkeypatch.setattr(m,'RUNTIME',runtime)
    con=m.db_connect(); ts=m.now()
    con.execute("INSERT INTO users(id,auth_handle,psk,enabled,label,note,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",('alice',m.allocate_auth_handle(con),b'p'*32,1,'Alice','',ts,ts)); con.commit()
    handle=bytes(con.execute('SELECT auth_handle FROM users WHERE id=?',('alice',)).fetchone()['auth_handle']).hex(); con.close()
    m.sync_user_credential('alice')
    assert runtime.read_text() == 'sentinel\n'
    path=Path(cp['server']['credential_dir'])/(handle+'.json')
    assert path.is_file()
    obj=m.json.loads(path.read_text())
    assert obj['auth_handle']==handle and obj['psk']==(b'p'*32).hex()


def test_disabled_user_removes_incremental_credential(tmp_path, monkeypatch):
    cp=_credential_test_env(tmp_path,monkeypatch)
    monkeypatch.setattr(m,'service_active',lambda:False)
    con=m.db_connect(); ts=m.now()
    con.execute("INSERT INTO users(id,auth_handle,psk,enabled,label,note,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",('alice',m.allocate_auth_handle(con),b'p'*32,1,'Alice','',ts,ts)); con.commit()
    handle=bytes(con.execute('SELECT auth_handle FROM users WHERE id=?',('alice',)).fetchone()['auth_handle']).hex(); con.close()
    m.sync_user_credential('alice')
    path=Path(cp['server']['credential_dir'])/(handle+'.json'); assert path.exists()
    con=m.db_connect(); con.execute('UPDATE users SET enabled=0 WHERE id=?',('alice',)); con.commit(); con.close()
    m.sync_user_credential('alice')
    assert not path.exists()


def test_validate_config_rejects_relative_credential_paths(tmp_path, monkeypatch):
    cp=_credential_test_env(tmp_path,monkeypatch)
    cp['server']['credential_dir']='relative/credentials'
    try:
        m.validate_config(cp)
    except SystemExit:
        pass
    else:
        raise AssertionError('relative credential_dir accepted')


def test_udp_lab_config_is_opt_in_and_survives_runtime_render(tmp_path, monkeypatch):
    cp = _credential_test_env(tmp_path, monkeypatch)
    runtime = tmp_path / 'etc' / 'server.json'
    monkeypatch.setattr(m, 'RUNTIME', runtime)
    monkeypatch.setattr(m, 'apply_server_read_permissions', lambda cp: None)
    monkeypatch.setattr(m, 'sync_all_credentials', lambda cp: None)
    loaded = m.load_conf()
    assert loaded.getboolean('server', 'enable_udp') is False
    assert loaded.getboolean('server', 'enable_udp_lab') is False
    m.render_runtime()
    assert m.json.loads(runtime.read_text())['transport']['enable_udp'] is False
    assert m.json.loads(runtime.read_text())['transport']['enable_udp_lab'] is False
    loaded['server']['enable_udp'] = 'true'
    loaded['server']['enable_udp_lab'] = 'true'
    m.save_conf(loaded)
    m.render_runtime()
    assert m.json.loads(runtime.read_text())['transport']['enable_udp'] is True
    assert m.json.loads(runtime.read_text())['transport']['enable_udp_lab'] is True


def test_relay_config_does_not_restart_origin(tmp_path, monkeypatch):
    _credential_test_env(tmp_path, monkeypatch)
    calls = []
    monkeypatch.setattr(m, 'require_root', lambda: None)
    monkeypatch.setattr(m, 'render_runtime', lambda **kw: calls.append('origin restart'))
    monkeypatch.setattr(m, 'generate_relay_files', lambda: calls.append('relay bundle'))
    monkeypatch.setattr(m, 'generate_origin_files', lambda: calls.append('origin files'))
    args = m.make_parser().parse_args(['config', 'set', 'relay.max_slots', '8'])
    m.config_set(args)
    assert m.load_conf()['relay']['max_slots'] == '8'
    assert calls == ['relay bundle']


def test_invalid_relay_settings_fail_before_writing(tmp_path, monkeypatch):
    import pytest

    _credential_test_env(tmp_path, monkeypatch)
    original = m.CONF.read_bytes()
    monkeypatch.setattr(m, 'require_root', lambda: None)
    monkeypatch.setattr(m, 'render_runtime', lambda **kw: pytest.fail('unexpected restart'))
    for key, value in [('max_body_bytes', 'bad'), ('max_body_bytes', '1023'), ('max_body_bytes', str(16*1024*1024+1)),
                       ('runtime_dir', 'relative-dir')]:
        args = m.make_parser().parse_args(['config', 'set', 'relay.' + key, value])
        with pytest.raises(SystemExit):
            m.config_set(args)
        assert m.CONF.read_bytes() == original


def test_sync_does_not_report_success_after_restart_failure(tmp_path, monkeypatch):
    import pytest

    _credential_test_env(tmp_path, monkeypatch)
    monkeypatch.setattr(m, 'RUNTIME', tmp_path/'etc'/'server.json')
    monkeypatch.setattr(m, 'apply_server_read_permissions', lambda cp: None)
    monkeypatch.setattr(m, 'sync_all_credentials', lambda cp: None)
    for status, active in [(1, True), (0, False)]:
        monkeypatch.setattr(m, 'service_action', lambda *a, **kw: status)
        monkeypatch.setattr(m, 'service_active', lambda: active)
        with pytest.raises(SystemExit):
            m.render_runtime(restart=True)


def test_existing_small_queue_can_use_adaptive_buffers(tmp_path, monkeypatch):
    import pytest
    cp = _credential_test_env(tmp_path, monkeypatch)
    cp['server']['aptcp_buffer_bytes'] = str(5*1024*1024)
    cp['limits']['global_queued_bytes'] = str(8*1024*1024)
    assert m.validate_config(cp)
    cp['limits']['global_queued_bytes'] = str(8*1024*1024-1)
    with pytest.raises(SystemExit):
        m.validate_config(cp)


def test_managed_restart_recovers_only_lost_running_gateways(monkeypatch):
    from types import SimpleNamespace

    origin = 'mbox-server.service'
    quic, native = 'mbox-quic.service', 'mbox-native-quic.service'
    monkeypatch.setattr(m, 'SERVICE', origin)
    for before, after, restore, status in [
        ({quic}, {origin}, True, 0),
        ({native}, {origin}, True, 0),
        ({quic, native}, {origin, native}, True, 0),
        (set(), {origin}, False, 0),
        (set(), set(), False, 1),
        ({native}, {origin, native}, False, 0),
        ({native}, set(), False, 1),
        ({native}, {origin}, False, 1),
    ]:
        calls = []
        active = before.copy()
        def systemctl(cmd, check):
            calls.append(cmd)
            if cmd[1] == 'restart':
                active.clear()
                active.update(after)
            elif restore:
                active.add(cmd[2])
            return SimpleNamespace(returncode=0)
        monkeypatch.setattr(m, 'run', systemctl)
        monkeypatch.setattr(m, 'service_active', lambda unit=origin: unit in active)
        assert m.service_action('restart', quiet=True) == status
        expected = [['systemctl', 'restart', origin]]
        if origin in after:
            expected += [['systemctl', 'start', u] for u in (quic, native) if u in before - after]
        assert calls == expected


def test_no_gateway_change_on_explicit_stop_lab_or_failed_restart(monkeypatch):
    from types import SimpleNamespace
    origin = 'mbox-server.service'
    for service, action, code in [(origin, 'stop', 0), ('mbox-lab.service', 'restart', 0),
                                  (origin, 'restart', 1)]:
        calls = []
        monkeypatch.setattr(m, 'SERVICE', service)
        monkeypatch.setattr(m, 'service_active', lambda unit: unit in (service, 'mbox-quic.service'))
        def fail_or_stop(cmd, check):
            calls.append(cmd)
            return SimpleNamespace(returncode=code)
        monkeypatch.setattr(m, 'run', fail_or_stop)
        assert m.service_action(action, quiet=True) == code
        assert calls == [['systemctl', action, service]]


def test_restart_cli_reports_gateway_failure(monkeypatch):
    from types import SimpleNamespace
    origin, quic = 'mbox-server.service', 'mbox-quic.service'
    monkeypatch.setattr(m, 'SERVICE', origin)
    monkeypatch.setattr(m.sys, 'argv', ['mboxctl', 'server', 'restart'])
    active = {origin, quic}
    monkeypatch.setattr(m, 'service_active', lambda unit=origin: unit in active)
    def systemctl(cmd, check):
        active.discard(quic)
        return SimpleNamespace(returncode=int(cmd[1] == 'start'))
    monkeypatch.setattr(m, 'run', systemctl)
    assert m.main() == 1


def test_auth_reload_remembers_gateway_before_legacy_daemon_exits(monkeypatch):
    import pytest
    from types import SimpleNamespace
    origin, quic = 'mbox-server.service', 'mbox-quic.service'
    monkeypatch.setattr(m, 'SERVICE', origin)
    monkeypatch.setattr('time.sleep', lambda _: None)
    for failed in (None, 'start', 'restart'):
        active = {origin, quic}
        calls = []
        monkeypatch.setattr(m, 'service_active', lambda unit=origin: unit in active)
        def systemctl(cmd, check):
            action, unit = cmd[1:]
            calls.append((action, unit))
            if action == 'reload':
                active.clear()
            elif action != failed or action == 'restart':
                # Origin may still be running even though restart failed.
                active.add(unit)
            return SimpleNamespace(returncode=int(action == failed))
        monkeypatch.setattr(m, 'run', systemctl)
        if failed:
            with pytest.raises(SystemExit) as error:
                m.service_hup()
            assert error.value.code == 1
        else:
            m.service_hup()
            assert active == {origin, quic}
        expected = [('reload', origin), ('restart', origin)]
        if failed != 'restart':
            expected.append(('start', quic))
        assert calls == expected
