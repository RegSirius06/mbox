from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_production_guard_retains_forty_five_seconds():
    guard = (ROOT / "relay/fcgi_guard.go").read_text()
    assert "var fcgiHardLimit = 45 * time.Second" in guard
    main = (ROOT / "relay/main.go").read_text()
    assert 'log.Print("FCGI_WATCHDOG_EXIT reason=request_deadline")' in main
    assert "os.Exit(1)" in main


def test_watchdog_injection_is_staging_only_and_fail_closed():
    tagged = (ROOT / "relay/fcgi_watchdog_staging.go").read_text()
    assert "//go:build mbox_fcgistage_watchdog" in tagged
    assert 'os.Getenv("MBOX_FCGI_STAGE_WATCHDOG") != "enabled"' in tagged
    assert "fcgiHardLimit = 2 * time.Second" in tagged
    runner = (ROOT / "tools/fcgi-staging/run.sh").read_text()
    assert "-tags mbox_fcgistage_watchdog" in runner
    assert "STAGING_REAL_WATCHDOG:" in runner
    assert "grep -q 'FCGI_WATCHDOG_EXIT reason=request_deadline'" in runner
