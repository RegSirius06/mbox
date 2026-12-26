package main

import (
	"encoding/json"
	"net"
	"os"
	"strings"
	"sync"
	"testing"
)

func TestSubscriptionLimits(t *testing.T) {
	var m, reloaded accessManager
	dir := t.TempDir()
	if err := m.load(dir); err != nil {
		t.Fatal(err)
	}
	h, id, scope := strings.Repeat("a", 32), strings.Repeat("b", 32), strings.Repeat("c", 64)
	if !m.allow(h, id, 100) {
		t.Fatal("unlimited legacy")
	}
	one, cap := 1, int64(100)
	if _, err := m.configure(h, accessChange{Devices: &one, Traffic: &cap}); err != nil {
		t.Fatal(err)
	}
	q := accessQuery{h, scope, deviceTag(scope, id), false}
	if r, e := m.query(q); e != nil || r.Count != 0 || strings.Join(r.Reasons, ",") != "activate" || m.allow(h, id, 0) {
		t.Fatal(r, e)
	}
	q.Activate = true
	for i := 0; i < 2; i++ {
		if r, e := m.query(q); e != nil || len(r.Reasons) != 0 || r.Count != 1 {
			t.Fatal(r, e)
		}
	}
	if m.allow(h, h, 1) || !m.allow(h, id, 37) {
		t.Fatal("device gate")
	}
	m.checkpoint()
	if err := reloaded.load(dir); err != nil {
		t.Fatal(err)
	}
	if !reloaded.allow(h, id, 63) || reloaded.allow(h, id, 0) {
		t.Fatal("quota boundary")
	}
	q.ID = deviceTag(scope, h)
	if r, e := reloaded.query(q); e != nil || strings.Join(r.Reasons, ",") != "traffic_limit,device_limit" {
		t.Fatal(r, e)
	}
	if r, e := reloaded.configure(h, accessChange{ResetTraffic: true, ResetDevices: true}); e != nil || r.Count != 0 || r.Used != 0 || reloaded.allow(h, id, 1) {
		t.Fatal(r, e)
	}
	if err := os.WriteFile(dir+"/"+h+".json", []byte("{}"), 0600); err != nil {
		t.Fatal(err)
	}
	if new(accessManager).load(dir) == nil {
		t.Fatal("corrupt state accepted")
	}
}

func TestSubscriptionConcurrent(t *testing.T) {
	m := accessManager{dir: t.TempDir()}
	one, cap := 1, int64(7)
	h, scope := strings.Repeat("a", 32), strings.Repeat("c", 64)
	if _, err := m.configure(h, accessChange{Devices: &one, Traffic: &cap}); err != nil {
		t.Fatal(err)
	}
	var wg sync.WaitGroup
	wins := make(chan string, 8)
	for i := 0; i < 8; i++ {
		id := strings.Repeat(string(rune('0'+i)), 32)
		wg.Add(1)
		go func() {
			defer wg.Done()
			r, e := m.query(accessQuery{h, scope, deviceTag(scope, id), true})
			if e != nil {
				t.Error(e)
			} else if len(r.Reasons) == 0 {
				wins <- id
			}
		}()
	}
	wg.Wait()
	if len(wins) != 1 {
		t.Fatal(len(wins))
	}
	id := <-wins
	if m.allow(h, id, 8) || m.allow(h, id, 1) {
		t.Fatal("oversized chunk")
	}
	if r, _ := m.configure(h, accessChange{}); r.Used != 0 || strings.Join(r.Reasons, ",") != "traffic_limit" {
		t.Fatal(r)
	}
}

func TestSubscriptionIssuerIPC(t *testing.T) {
	m := &accessManager{dir: t.TempDir()}
	one := 1
	h := strings.Repeat("a", 32)
	if _, err := m.configure(h, accessChange{Devices: &one}); err != nil {
		t.Fatal(err)
	}
	for _, activate := range []bool{false, true} {
		client, server := net.Pipe()
		go m.serve(server)
		q := map[string]any{"handle": h, "scope": strings.Repeat("b", 64), "id": strings.Repeat("c", 64), "activate": activate}
		if err := json.NewEncoder(client).Encode(q); err != nil {
			t.Fatal(err)
		}
		var r accessReport
		if err := json.NewDecoder(client).Decode(&r); err != nil {
			t.Fatal(err)
		}
		client.Close()
		if activate && r.Count != 1 || !activate && (r.Count != 0 || strings.Join(r.Reasons, ",") != "activate") {
			t.Fatal(r)
		}
	}
}
