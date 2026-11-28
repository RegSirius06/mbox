"""Passive HTTPS must not poll or keep an expired server session alive."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_passive_https_does_not_keepalive_a_quiescent_tunnel():
    health = (ROOT / 'client/health.go').read_text()
    helper = (ROOT / 'client/passive_idle.go').read_text()
    origin = (ROOT / 'server/maintenance.go').read_text()
    assert 'cutoff := now.Add(-5 * time.Minute)' in origin
    assert 'if !waitForPassiveIdle(t.done, t.healthWake)' in health
    assert '3*time.Minute' not in health
    assert 'time.NewTimer' not in helper
    assert 'case <-wake:' in helper
    assert 'case <-done:' in helper
