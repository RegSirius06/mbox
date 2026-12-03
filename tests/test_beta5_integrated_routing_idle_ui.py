"""Release regression contracts backed by Go tests and actual Android source."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT/'android/app/src/main/java/io/mbox/android'

def test_one_global_subscription_marker_and_local_profile_collection():
    subscriptions=(ANDROID/'SubscriptionStore.java').read_text()
    main=(ANDROID/'MainActivity.java').read_text()
    local=(ANDROID/'DirectProfiles.java').read_text()
    assert 'id.equals(activeId(c)) && p.getString("id").equals(selectedEndpoint(c,id))' in subscriptions
    assert 'this::showDirectProfiles' in main
    assert 'new Thread(() -> {' in main
    assert 'if (wasActive) {' in subscriptions and 'ProfileStore.deleteActiveProfile(c);' in subscriptions
    assert 'Local profile identity collision' in local
    assert 'p.quicUrl + "|" + p.egressId' in local

def test_profile_switch_prevents_connect_during_credential_replacement():
    main=(ANDROID/'MainActivity.java').read_text()
    assert 'subscriptionConnecting = true;' in main
    assert 'connectButton.setEnabled(hasProfile && !subscriptionConnecting' in main
    assert 'subscriptionConnecting = false; uiMessage = "Profile selected"' in main

def test_legacy_open_is_rejected_and_unrouted_tcp_udp_never_dial_default():
    crypto=(ROOT/'server/crypto.go').read_text()
    client=(ROOT/'client/crypto.go').read_text()
    tcp=(ROOT/'server/streams.go').read_text()
    udp=(ROOT/'server/udp_flows.go').read_text()
    assert 'parseNoiseOpenPayload(' not in crypto
    assert 'invalid routed Noise OPEN payload' in crypto
    assert 'if !validDeviceID(openDeviceID) || !mboxwire.ValidEgressID(egressID)' in client
    assert 'upstream = socksAddr' not in tcp
    assert 'upstream = socksAddr' not in udp
    assert 'egress not configured' in tcp and 'egress not configured' in udp

def test_mbd3_logical_health_is_single_and_event_woken():
    recovery=(ROOT/'client/mbd3_recovery.go').read_text()
    health=(ROOT/'client/health.go').read_text()
    assert 'func (t *tunnel) healthLoop' not in health
    assert '3*time.Minute' not in health
    assert 'case <-inner.healthWake:' in recovery
    assert 'case <-current.done:' in recovery


def test_connect_button_reacts_immediately_and_throttles_duplicate_starts():
    main=(ANDROID/'MainActivity.java').read_text()
    assert 'if (connectPending) return;' in main
    assert 'connectRequestedAt = android.os.SystemClock.elapsedRealtime();' in main
    assert 'connectButton.setEnabled(hasProfile && !subscriptionConnecting && !connectPending' in main
    assert 'if (result == RESULT_OK) startVpn();' in main
    assert 'VPN permission denied' in main
    assert 'Could not start VPN service' in main
