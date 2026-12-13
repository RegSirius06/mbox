"""Profile UI acceptance checks independent of adjacent comments/method order."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
MAIN = (ROOT/'android/app/src/main/java/io/mbox/android/MainActivity.java').read_text()
LANG = (ROOT/'android/app/src/main/java/io/mbox/android/UiLanguage.java').read_text()


def body(name):
    rx = r'(?m)^\s*private\s+void\s+'+name+r'\s*\([^\n]*\)\s*\{'
    m = re.search(rx, MAIN)
    assert m, 'Missing method '+name
    depth = 0
    for i in range(m.end()-1, len(MAIN)):
        if MAIN[i] == '{': depth += 1
        if MAIN[i] == '}':
            depth -= 1
            if not depth: return MAIN[m.start():i+1]
    raise AssertionError('Missing closing brace')


def test_simple_profile_page():
    hub = body('showProfileHub')
    assert 'MBOX_BETA5_SIMPLE_PROFILE_HUB' in MAIN
    assert '"Change location"' in hub and 'this::chooseLocationFromHome' in hub
    assert '"Add connection"' in hub and 'this::showImportDialog' in hub
    assert '"My subscriptions"' in hub and 'SubscriptionStore.ids(this)' in hub
    assert 'showSubscriptionActions(id)' in hub
    assert '"Import from clipboard"' in hub and 'this::importFromClipboard' in hub
    assert '"More options"' in hub and 'this::showProfileExtras' in hub
    assert 'getPackageName().equals("io.mbox.android.lab")' in hub
    assert 'this::pickLabProfileFile' in hub
    assert 'No subscriptions saved yet.' in hub
    assert '"Manage all subscriptions"' not in hub
    assert '"Add HTTPS subscription"' not in hub
    assert 'ProfileStore.profileName(this)' in hub


def test_advanced_actions_preserved():
    more = body('showProfileExtras')
    assert 'refreshSubscription(true)' in more
    assert 'SubscriptionStore.activateDirect(this)' in more
    assert 'showDeleteDirectProfile()' in more
    assert 'if (!vpnStopped())' in more
    assert 'R.style.MBoxDialog' in more
    assert 'showStopVpnForEditing()' in MAIN


def test_subscriptions_and_actions():
    subs = body('showSubscriptions')
    actions = body('showSubscriptionActions')
    for x in ('SubscriptionStore.ids(this)', 'showSubscriptionActions(id)',
              'showSubscriptionDialog', 'refreshSubscription(true)'):
        assert x in subs
    for x in ('showSubscriptionEndpoints(id)', 'refreshOneSubscription(id)',
              'SubscriptionStore.activate(this, id)', 'SubscriptionStore.remove(this, id)',
              'showStopVpnForEditing()'):
        assert x in actions


def test_language_keys_are_not_duplicate():
    assert 'MBOX_BETA5_SIMPLE_PROFILE_HUB' in LANG
    for label in ('CURRENT CONNECTION','Change location','Add connection', 'My subscriptions',
                  'More options', 'No subscriptions saved yet.', 'Choose location'):
        assert LANG.count('{"' + label + '",') == 1


def test_vpn_control_not_reworked():
    hub = body('showProfileHub')
    assert 'startService(' not in hub
    assert 'SubscriptionStore.remove(' not in hub
    assert 'SubscriptionStore.activate(' not in hub
    assert 'MBoxVpnService.ACTION_SWITCH_SUBSCRIPTION' in MAIN
    assert 'SubscriptionStore.selectEndpoint(this, id, index)' in MAIN
