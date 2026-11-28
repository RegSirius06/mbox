from pathlib import Path
import importlib.util
import json
import tempfile

module = Path(__file__).resolve().parents[1] / 'tools/plan-beta5-routes.py'
spec = importlib.util.spec_from_file_location('beta5_route_audit', module)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_detects_missing_explicit_routes(tmp_path):
    (tmp_path / 'mbox.conf').write_text('[server]\nupstream=127.0.0.1:2080\n')
    a = m.audit(tmp_path)
    assert not a['ready_for_route_code_change']
    assert a['route_count'] == 0
    assert len(a['blockers']) == 2


def test_equal_routes_no_implicit_default(tmp_path):
    (tmp_path / 'mbox.conf').write_text('[server]\nupstream=127.0.0.1:2080\n')
    (tmp_path / 'subscription-endpoints.json').write_text(json.dumps({'endpoints': [
        {'id': 'quic', 'name':'Direct', 'url':'https://vps.example/q'},
        {'id': 'reg', 'name':'REG.RU', 'url':'https://regru.example/r'}]}))
    (tmp_path / 'egress.json').write_text(json.dumps({'exits': [
        {'id': 'dk', 'name':'Denmark','upstream':'127.0.0.1:2081'},
        {'id': 'kz', 'name':'Kazakhstan','upstream':'[::1]:2082'}]}))
    a = m.audit(tmp_path)
    assert a['ready_for_route_code_change']
    assert [r['id'] for r in a['routes']] == ['quic_dk','quic_kz','reg_dk','reg_kz']
    assert '127.0.0.1:2080' not in json.dumps(a)


def test_refuses_unsafe_egress_and_ingress(tmp_path):
    (tmp_path / 'mbox.conf').write_text('[server]\n')
    (tmp_path / 'subscription-endpoints.json').write_text(json.dumps({'endpoints': [
        {'id':'reg','name':'REG','url':'https://user:password@reg.example/v'}]}))
    (tmp_path / 'egress.json').write_text(json.dumps({'exits': [
        {'id':'dk','name':'Denmark','upstream':'8.8.8.8:53'}]}))
    a = m.audit(tmp_path)
    assert not a['ready_for_route_code_change']
    assert len(a['blockers']) == 2


def test_rejects_expanded_id_and_collisions(tmp_path):
    (tmp_path / 'mbox.conf').write_text('[server]\n')
    (tmp_path / 'subscription-endpoints.json').write_text(json.dumps({'endpoints': [
        {'id':'a'*32,'name':'Name','url':'https://reg.example/v'}]}))
    (tmp_path / 'egress.json').write_text(json.dumps({'exits': [
        {'id':'dk','name':'Denmark','upstream':'127.0.0.1:2000'}]}))
    a=m.audit(tmp_path)
    assert not a['ready_for_route_code_change']
    assert any('32 characters' in s for s in a['blockers'])


def test_lab_manifest_uses_original_launcher():
    root = Path(__file__).resolve().parents[1]
    lab = (root/'android/app/src/lab/AndroidManifest.xml').read_text()
    main = (root/'android/app/src/main/AndroidManifest.xml').read_text()
    assert 'android:icon="@drawable/ic_mbox_lab"' not in lab
    assert 'android:icon="@mipmap/ic_launcher"' in main
    assert 'tools:replace="android:label"' in lab
    assert (root/'android/app/src/main/res/drawable-nodpi/mbox_launcher_art.png').is_file()
