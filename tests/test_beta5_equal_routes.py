"""beta.5 routes: one canonical subscription token, no hidden default egress."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_server_route_never_falls_back_to_socksaddr():
    src = (ROOT / 'server/egress.go').read_text()
    assert 'explicit egress ID required' in src
    assert 'return socksAddr, nil' not in src


def test_subscription_has_no_virtual_primary_and_is_v2_only():
    src = (ROOT / 'tools/mbox-subscription/mbox_subscription.py').read_text()
    assert "'version': 2," in src
    assert "'id': 'primary'" not in src
    assert 'default_exit_label' not in src
    assert "'link': profile_link(ctl, row['id'], x, e" in src


def test_stable_subscription_token_issuer_left_unchanged():
    src = (ROOT / 'tools/mbox-subscription/mbox_subscription.py').read_text()
    tree = ast.parse(src)
    funcs={n.name:n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
    # The tokens, digest and subscription database are not touched by this change.
    assert {'get_or_create_subscription','primary_token','subscription_document'} <= set(funcs)
    assert 'subscription_tokens' in src and 'subscription_primary' in src


def test_cli_requires_explicit_route_for_qr_and_links():
    src = (ROOT / 'tools/mboxctl/mboxctl.py').read_text()
    assert 'def checked_explicit_egress' in src
    # All four CLI entrypoints (link, app-link, qr, export) require the route.
    assert src.count('q.add_argument("--egress-id",required=True)') == 4
    assert '"egress_id":route' in src


def test_admin_has_no_default_exit_action():
    backend=(ROOT/'tools/mbox-admin/mbox_admin.py').read_text()
    frontend=(ROOT/'tools/mbox-admin/index.html').read_text()
    assert 'exit_default_get' not in backend
    assert 'exit_default_set' not in backend
    assert 'exitdefaultform' not in frontend
    assert 'd.egress_id=id;' in frontend
