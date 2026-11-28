from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_watchdog_drains_before_worker_wide_exit():
    guard = (ROOT / "relay/fcgi_guard.go").read_text()
    main = (ROOT / "relay/main.go").read_text()
    assert "fcgiWatchdogGrace = 25 * time.Second" in guard
    assert "fcgiWatchdogWithGrace(metrics.wrap(handler), fcgiHardLimit, fcgiWatchdogGrace" in main
    assert "draining.Store(true)" in guard
    assert "Retry-After" in guard
    assert "time.AfterFunc(grace, expired)" in guard
    assert 'log.Print("FCGI_WATCHDOG_EXIT reason=request_deadline")' in main
    assert "os.Exit(1)" in main


def test_staging_watchdog_grace_isolated_from_production():
    stage = (ROOT / "relay/fcgi_watchdog_staging.go").read_text()
    runner = (ROOT / "tools/fcgi-staging/run.sh").read_text()
    assert "//go:build mbox_fcgistage_watchdog" in stage
    assert 'os.Getenv("MBOX_FCGI_STAGE_WATCHDOG") != "enabled"' in stage
    assert "fcgiHardLimit = 2 * time.Second" in stage
    assert "fcgiWatchdogGrace = 3 * time.Second" in stage
    assert '"$crash_test" == 4' in runner
    assert "STAGING_WATCHDOG_DRAIN: healthy_200=1 stuck_failed=1" in runner
