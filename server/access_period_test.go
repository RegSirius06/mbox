package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
)

const periodStart int64 = 1700000000

func periodTestManager(t *testing.T, now *int64) (*accessManager, string) {
	t.Helper()
	return &accessManager{dir: t.TempDir(), now: func() int64 { return *now }}, strings.Repeat("a", 32)
}

func periodEdit(t *testing.T, m *accessManager, h, input string) accessReport {
	t.Helper()
	var change accessChange
	if err := json.Unmarshal([]byte(input), &change); err != nil {
		t.Fatal(err)
	}
	r, err := m.configure(h, change)
	if err != nil || r.PeriodAPI != 1 {
		t.Fatal(r, err)
	}
	return r
}

func TestAccessPeriodPaidAutomatic(t *testing.T) {
	now := periodStart
	m, h := periodTestManager(t, &now)
	r := periodEdit(t, m, h, `{"bytes":10,"period":{"days":2,"anchor":0,"paid":true,"auto":true,"periods":3},"expected_period":null}`)
	if r.Period.End != now+2*accessDay || !m.allow(h, "", 10) || m.allow(h, "", 0) {
		t.Fatalf("active quota: %+v", r)
	}
	now = r.Period.End - 1
	if m.allow(h, "", 1) {
		t.Fatal("refunded before the boundary")
	}
	now++
	if !m.allow(h, "", 7) || m.allow(h, "", 4) {
		t.Fatal("first admitted payload must settle the previous period")
	}
	r = periodEdit(t, m, h, "{}")
	if r.Used != 7 || r.Period.Periods != 2 || r.Period.End != periodStart+4*accessDay {
		t.Fatal(r)
	}
	reloaded := &accessManager{now: m.now}
	if err := reloaded.load(m.dir); err != nil {
		t.Fatal(err)
	}
	now = periodStart + 1000*accessDay
	if reloaded.allow(h, "", 0) || reloaded.allow(h, "", 1) {
		t.Fatal("downtime must not grant credit")
	}
	r, err := reloaded.query(accessQuery{Handle: h})
	if err != nil || r.Period.End != 0 || r.Period.Periods != 0 || r.Used != 0 ||
		strings.Join(r.Reasons, ",") != "period_expired" {
		t.Fatal(r, err)
	}
	r = periodEdit(t, reloaded, h, `{"reset_traffic":true}`)
	if reloaded.allow(h, "", 0) || len(r.Reasons) != 1 {
		t.Fatal("reset must not reactivate a stopped period")
	}
}

func TestAccessPeriodManualAndBulk(t *testing.T) {
	now := periodStart
	m, h := periodTestManager(t, &now)
	r := periodEdit(t, m, h, `{"bytes":100,"period":{"days":30,"anchor":0,"paid":true,"auto":false,"periods":4}}`)
	if !m.allow(h, "", 7) {
		t.Fatal("active")
	}
	before, _ := json.Marshal(r.Period)
	for i := 0; i < 2; i++ {
		r = periodEdit(t, m, h, `{"period_days":20,"period_anchor":1699999000}`)
		// Current unchanged plus ceil(90/20) future credits.
		if r.Period.Periods != 6 || r.Period.End != periodStart+30*accessDay || r.Used != 7 {
			t.Fatal(r)
		}
	}
	if _, err := m.configure(h, accessChange{ExpectedPeriod: before, ResetTraffic: true}); err == nil {
		t.Fatal("stale write")
	}
	if r := periodEdit(t, m, strings.Repeat("b", 32), `{"period_days":20}`); r.Period != nil {
		t.Fatal("bulk migration created a schedule")
	}
	now += 200 * accessDay
	r = periodEdit(t, m, h, "{}")
	if r.Period.End != 0 || r.Period.Periods != 5 || m.allow(h, "", 0) || r.Used != 0 {
		t.Fatal("manual stop must retain unspent credit", r)
	}
	r = periodEdit(t, m, h, `{"period":{"days":30,"anchor":0,"paid":true,"auto":false}}`)
	if r.Period.Periods != 4 || r.Period.End != 0 {
		t.Fatal("ceil(100/30), no implicit reactivation", r)
	}
	r = periodEdit(t, m, h, `{"period":{"days":30,"anchor":0,"paid":true,"auto":false,"periods":4}}`)
	if r.Period.End != now+30*accessDay || !m.allow(h, "", 8) {
		t.Fatal("manual renewal", r)
	}
	r = periodEdit(t, m, h, `{"period":{"days":0}}`)
	if r.Used != 8 || r.Period != nil || r.Traffic != 100 {
		t.Fatal("untimed quota must preserve usage", r)
	}
}

func TestAccessPeriodCommonGrid(t *testing.T) {
	now := periodStart
	m, h := periodTestManager(t, &now)
	r := periodEdit(t, m, h, `{"period":{"days":3,"anchor":1699913600,"paid":false,"auto":true}}`)
	if r.Period.End != now+2*accessDay {
		t.Fatal("initial partial window", r)
	}
	end := r.Period.End
	periodEdit(t, m, h, `{"period_days":2}`)
	now = end
	r = periodEdit(t, m, h, "{}")
	if r.Period.End != end+3*accessDay {
		t.Fatal("first renewal must not be shortened", r)
	}
	now += 100 * accessDay
	r = periodEdit(t, m, h, `{"period":{"days":2,"anchor":1699913600,"paid":false,"auto":false}}`)
	if r.Period.End != now+accessDay || r.Period.Periods != 1 {
		t.Fatal("lost shared alignment", r)
	}
	now = r.Period.End
	if m.allow(h, "", 0) {
		t.Fatal("free manual stop")
	}
}

func TestAccessPeriodConcurrentRollover(t *testing.T) {
	now := periodStart
	m, h := periodTestManager(t, &now)
	periodEdit(t, m, h, `{"bytes":9,"period":{"days":1,"anchor":0,"paid":true,"auto":true,"periods":2}}`)
	now += accessDay
	var ok atomic.Int64
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if m.allow(h, "", 1) {
				ok.Add(1)
			}
		}()
	}
	wg.Wait()
	r := periodEdit(t, m, h, "{}")
	if ok.Load() != 9 || r.Used != 9 || r.Period.Periods != 1 {
		t.Fatal(ok.Load(), r)
	}
}

func TestAccessPeriodRejectsInvalidAndStorageFailure(t *testing.T) {
	now := periodStart
	m, h := periodTestManager(t, &now)
	for _, input := range []string{
		`{"period":{}}`, `{"period_days":0}`, `{"period_anchor":-1}`,
		`{"period":{"days":0},"period_days":1}`,
		`{"period":{"days":3,"anchor":0,"paid":true,"auto":false}}`,
		`{"period":{"days":3,"anchor":0,"paid":false,"auto":false,"periods":2}}`,
		`{"period":{"days":3,"anchor":0,"paid":true,"auto":true,"periods":-1}}`,
		`{"period":{"days":3,"anchor":0,"paid":true,"auto":true,"periods":100001}}`,
		`{"period":{"days":3651,"anchor":0,"paid":false,"auto":true}}`,
	} {
		var c accessChange
		if json.Unmarshal([]byte(input), &c) != nil {
			t.Fatal(input)
		}
		if _, err := m.configure(h, c); err == nil {
			t.Fatal(input)
		}
	}
	r := periodEdit(t, m, h, `{"period":{"days":1,"anchor":0,"paid":true,"auto":true,"periods":2}}`)
	stale, _ := json.Marshal(r.Period)
	raw, err := os.ReadFile(filepath.Join(m.dir, h+".json"))
	var saved accessState
	if err != nil || json.Unmarshal(raw, &saved) != nil || saved.Version != 2 {
		t.Fatal("older Origin should reject timed records")
	}
	now += accessDay
	dir := m.dir
	m.dir = filepath.Join(dir, "missing")
	if m.allow(h, "", 0) {
		t.Fatal("rollover persistence failure granted access")
	}
	m.dir = dir
	if _, err := m.configure(h, accessChange{ExpectedPeriod: stale, ResetDevices: true}); err == nil {
		t.Fatal("must settle expired window before comparing state")
	}
	if _, err := m.configure(h, accessChange{ExpectedPeriod: json.RawMessage("null")}); err == nil {
		t.Fatal("expected absence")
	}
	r = periodEdit(t, m, h, "{}")
	if r.Period.Periods != 1 || r.Period.End != now+accessDay {
		t.Fatal("retry consumed incorrect credit", r)
	}
}
