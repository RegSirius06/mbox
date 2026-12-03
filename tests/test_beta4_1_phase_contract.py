"""Fine-grained UI stages must be derived from actual connection steps."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT / 'android/app/src/main/java/io/mbox/android'

def test_runtime_phases_visible_in_ui_and_notification():
    service = (ANDROID / 'MBoxVpnService.java').read_text()
    ui = (ANDROID / 'MainActivity.java').read_text()
    assert 'getConnectionPhase()' in service
    assert 'getConnectionPhase()' in ui
    for stage in ('Preparing protected carrier gateways', 'Refreshing protected carrier gateways',
                  'Noise authenticated', 'Checking authenticated remote',
                  'MBD3 recovering authenticated carrier', 'Retry after'):
        assert stage in service
    assert 'notifications.submit(state == State.CONNECTED)' in service
    assert 'CoreDiagnostics.healthVerified(line)' in service
    assert 'NET stage=MBOX_HEALTH code=OK' in (ANDROID/'CoreDiagnostics.java').read_text()


def test_background_probes_adaptive_and_no_public_endpoints():
    source = (ROOT / 'client/health.go').read_text()
    recovery = (ROOT / 'client/mbd3_recovery.go').read_text()
    assert 'interval = 10 * time.Second' in recovery
    assert re.search(r'\bhealthIdleInterval\s*=\s*90\s*\*\s*time\.Second\b', source)
    assert 'inner.activeStreams() > 0' in recovery
    assert 'framePing' in source
    assert 'http://' not in source and 'https://' not in source
