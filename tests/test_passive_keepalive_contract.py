"""MBD3 health is owned by one logical session; detached origins expire."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_mbd3_logical_health_and_origin_expiry():
    health = (ROOT / 'client/health.go').read_text()
    recovery = (ROOT / 'client/mbd3_recovery.go').read_text()
    origin = (ROOT / 'server/maintenance.go').read_text()
    assert 'cutoff := now.Add(-5 * time.Minute)' in origin
    assert 'func (t *tunnel) healthLoop' not in health
    assert '3*time.Minute' not in health
    assert 'case <-inner.healthWake:' in recovery
    assert 'case <-ctx.Done():' in recovery
    assert 'expireMBD3Origins' in origin
