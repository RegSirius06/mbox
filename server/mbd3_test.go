package main

import (
	"bufio"
	"bytes"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"

	aptcp "github.com/Doctorgth/ptcp_go"
	"github.com/RegSirius06/mbox/common/mbd3"
	"github.com/RegSirius06/mbox/common/noise"
	mboxwire "github.com/RegSirius06/mbox/common/wire"
)

func TestMBD3AuthenticatedVersion(t *testing.T) {
	oldPolicies, oldStatic := clientPolicies, serverStaticPrivate
	defer func() {
		clientPolicies, serverStaticPrivate = oldPolicies, oldStatic
	}()
	psk := bytes.Repeat([]byte{0x41}, 32)
	priv := bytes.Repeat([]byte{0x33}, 32)
	keys, err := noise.KeypairFromPrivate(priv)
	if err != nil {
		t.Fatal(err)
	}
	serverStaticPrivate = priv
	clientPolicies = map[string]clientPolicy{"test-phone": {PSK: psk}}
	const sid = "0123456789abcdef0123456789abcdef"
	for _, tc := range []struct {
		version string
		want    bool
	}{
		{"MBD2", false}, {"MBD3", true}, {"MBD1", false},
	} {
		hs, err := noise.NewInitiator(psk, keys.Public, mboxwire.NoisePrologue("test-phone"), rand.Reader)
		if err != nil {
			t.Fatal(err)
		}
		payload := append([]byte(tc.version), make([]byte, 16)...)
		payload = append(payload, 2, 'd', 'k')
		msg, _, _, err := hs.WriteMessage(payload)
		if err != nil {
			t.Fatal(err)
		}
		body := append([]byte{byte(len("test-phone"))}, []byte("test-phone")...)
		body = append(body, msg...)
		cs, reply, err := serverHandshake(body, sid)
		if !tc.want {
			if err == nil {
				t.Fatalf("accepted disabled/unknown %s", tc.version)
			}
			continue
		}
		if err != nil {
			t.Fatal(err)
		}
		if cs.egressID != "dk" {
			t.Fatal("wrong authenticated protocol/route")
		}
		got, _, _, err := hs.ReadMessage(reply)
		if err != nil {
			t.Fatal(err)
		}
		want := "MBD3" + sid
		if string(got) != want {
			t.Fatal("wrong version reply")
		}
	}
}

// Real client binary + actual Noise OPEN/UP/DOWN/CLOSE + actual APTCP
// on loopback. A test HTTP handler deliberately omits only the frontend-to-
// Origin HMAC middleware; it is not a public test server or deployment.
// Two MBD3 devices share the same credentials/Origin independently.
func TestMBD3HTTPIndependentSessions(t *testing.T) {
	if os.Getenv("MBOX_MBD3_E2E") != "1" {
		t.Skip("set MBOX_MBD3_E2E=1 for subprocess integration")
	}
	// httptest bypasses main(), including the production APTCP log filter.
	oldLog := log.Writer()
	log.SetOutput(mbd3.SafeLogWriter(oldLog))
	defer log.SetOutput(oldLog)
	dir := t.TempDir()
	exe := filepath.Join(dir, "mbox-client")
	build := exec.Command("go", "build", "-race", "-mod=readonly", "-o", exe, "../client")
	if out, err := build.CombinedOutput(); err != nil {
		t.Fatalf("client build: %v\n%s", err, out)
	}
	oldPolicies, oldStatic, oldBase, oldCover, oldLimiter, oldEgress := clientPolicies, serverStaticPrivate, basePath, coverCfg, preAuthLimiter, egressConfigFile
	defer func() {
		clientPolicies, serverStaticPrivate, basePath, coverCfg, preAuthLimiter, egressConfigFile = oldPolicies, oldStatic, oldBase, oldCover, oldLimiter, oldEgress
	}()
	if len(sessions) != 0 || totalStreams.Load() != 0 || globalQueuedBytes.Load() != 0 {
		t.Fatal("test must start with clean session accounting")
	}
	udpTest := os.Getenv("MBOX_MBD3_UDP") == "1"
	oldUDP := enableUDPLabServer
	if udpTest {
		enableUDPLabServer = true
	}
	defer func() { enableUDPLabServer = oldUDP }()
	psk := bytes.Repeat([]byte{0x51}, 32)
	priv := bytes.Repeat([]byte{0x32}, 32)
	keys, err := noise.KeypairFromPrivate(priv)
	if err != nil {
		t.Fatal(err)
	}
	serverStaticPrivate = priv
	clientPolicies = map[string]clientPolicy{"test-phone": {PSK: psk, AccountID: "test-account"}}
	// Optional load regression: twelve devices on separate accounts under
	// the normal Origin queue budget. Keep device 2 for the recovery checks.
	var extraDevices []string
	if os.Getenv("MBOX_MBD3_MANY") == "1" {
		for _, device := range strings.Split("13456789abc", "") {
			id := "test-phone-" + device
			clientPolicies[id] = clientPolicy{PSK: psk, AccountID: id}
			if device != "1" {
				extraDevices = append(extraDevices, device)
			}
		}
	}
	basePath = "/mbd3-test"
	coverCfg.Path = "/cover/"
	preAuthLimiter = newHandshakeLimiter(32, 64)
	egress, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer egress.Close()
	go func() {
		for {
			c, err := egress.Accept()
			if err != nil {
				return
			}
			go serveMBD3TestSOCKS(c)
		}
	}()
	egressConfigFile = filepath.Join(dir, "egress.json")
	write := func(path string, data []byte) {
		t.Helper()
		if err := os.WriteFile(path, data, 0600); err != nil {
			t.Fatal(err)
		}
	}
	eb, err := json.Marshal(map[string]any{"exits": []map[string]string{{"id": "dk", "name": "test", "upstream": egress.Addr().String()}}})
	if err != nil {
		t.Fatal(err)
	}
	write(egressConfigFile, eb)
	pskPath, pubPath := filepath.Join(dir, "psk"), filepath.Join(dir, "pub")
	write(pskPath, []byte(hex.EncodeToString(psk)))
	write(pubPath, []byte(hex.EncodeToString(keys.Public)))
	mux := http.NewServeMux()
	registerHTTPHandlers(mux)
	var hs *httptest.Server
	var relayMarker []byte
	if os.Getenv("MBOX_MBD3_HOSTILE_RELAY") == "1" {
		if os.Getenv("MBOX_MBD3_GATEWAYS") == "1" {
			t.Fatal("run relay and gateway-double tests separately")
		}
		var random [32]byte
		if _, err := rand.Read(random[:]); err != nil {
			t.Fatal(err)
		}
		relayMarker = []byte(hex.EncodeToString(random[:]))
		hs = newMBD3TestHostileRelay(t, mux, dir, relayMarker)
	} else {
		hs = httptest.NewServer(mux)
	}
	defer func() {
		hs.Close()
		closeAllSessions()
		if !waitForResourcesReleased(5 * time.Second) {
			t.Errorf("resources not released: streams=%d queued=%d", totalStreams.Load(), globalQueuedBytes.Load())
		}
	}()
	var gateways *mbd3TestGateways
	if os.Getenv("MBOX_MBD3_GATEWAYS") == "1" {
		gateways = newMBD3TestGateways(t, mux)
		defer gateways.close()
		gateways.selectPath(t, "QUIC")
		if udpTest {
			ln, err := startOriginDatagrams(gateways.quic + ".dgram")
			if err != nil {
				t.Fatal(err)
			}
			defer ln.Close()
		}
	}
	var mbd3Listen string
	start := func(version, device string, recovering bool) (net.Conn, func()) {
		t.Helper()
		l, e := net.Listen("tcp", "127.0.0.1:0")
		if e != nil {
			t.Fatal(e)
		}
		addr := l.Addr().String()
		l.Close()
		cfg := filepath.Join(dir, version+".json")
		clientID := "test-phone"
		if len(extraDevices) != 0 && !recovering {
			clientID += "-" + device
		}
		obj := map[string]any{"transport": map[string]any{"listen": addr, "url": hs.URL + basePath, "egress_id": "dk"}, "crypto": map[string]any{"client_id": clientID, "psk_file": pskPath, "server_public_key_file": pubPath, "device_id": strings.Repeat(device, 32)}}
		if recovering {
			mbd3Listen = addr
			if udpTest {
				obj["transport"].(map[string]any)["enable_udp"] = true
			}
		}
		if recovering && gateways != nil {
			obj["transport"].(map[string]any)["url"] = "https://mbd3.test.invalid" + basePath
		}
		raw, e := json.Marshal(obj)
		if e != nil {
			t.Fatal(e)
		}
		write(cfg, raw)
		lf, e := os.Create(filepath.Join(dir, version+".log"))
		if e != nil {
			t.Fatal(e)
		}
		cmd := exec.Command(exe, "-config", cfg)
		for _, v := range os.Environ() {
			if !strings.HasPrefix(v, "MBOX_") {
				cmd.Env = append(cmd.Env, v)
			}
		}
		if recovering && gateways != nil {
			cmd.Env = append(cmd.Env, "MBOX_MBD3_CARRIERS="+gateways.descriptor)
			if udpTest {
				cmd.Env = append(cmd.Env, "MBOX_DATAGRAM=1")
			}
		}
		cmd.Stdout, cmd.Stderr = lf, lf
		if e = cmd.Start(); e != nil {
			lf.Close()
			t.Fatal(e)
		}
		done := make(chan error, 1)
		go func() { done <- cmd.Wait() }()
		stop := func() {
			_ = cmd.Process.Signal(os.Interrupt)
			select {
			case e := <-done:
				if e != nil {
					t.Errorf("%s exit: %v", version, e)
				}
			case <-time.After(5 * time.Second):
				_ = cmd.Process.Kill()
				<-done
				t.Errorf("%s shutdown timed out", version)
			}
			_ = lf.Close()
			if t.Failed() {
				raw, _ := os.ReadFile(lf.Name())
				t.Logf("%s log:\n%s", version, raw)
			}
		}
		deadline := time.Now().Add(25 * time.Second)
		for time.Now().Before(deadline) {
			c, e := net.DialTimeout("tcp", addr, 200*time.Millisecond)
			if e == nil {
				return c, stop
			}
			time.Sleep(50 * time.Millisecond)
		}
		stop()
		t.Fatalf("%s listener not ready", version)
		return nil, nil
	}
	c2, stop2 := start("independent", "1", false)
	defer stop2()
	defer c2.Close()
	mbd3TestConnect(t, c2)
	c3, stop3 := start("recovering", "2", true)
	defer func() {
		if stop3 != nil {
			stop3()
		}
	}()
	defer c3.Close()
	mbd3TestConnect(t, c3)
	peers := []net.Conn{c2}
	for _, device := range extraDevices {
		c, stop := start("peer-"+device, device, false)
		defer stop()
		defer c.Close()
		mbd3TestConnect(t, c)
		peers = append(peers, c)
	}
	checkPeers := func(phase string) {
		t.Helper()
		if len(extraDevices) == 0 {
			return
		}
		// Offer traffic on every existing TCP before reading any replies.
		want := make([][]byte, len(peers))
		for i, c := range peers {
			_ = c.SetDeadline(time.Now().Add(15 * time.Second))
			want[i] = bytes.Repeat([]byte(fmt.Sprintf("peer-%d-%s", i, phase)), 1024)
			if _, err := c.Write(want[i]); err != nil {
				t.Fatalf("peer %d %s write: %v", i, phase, err)
			}
		}
		for i, c := range peers {
			got := make([]byte, len(want[i]))
			if _, err := io.ReadFull(c, got); err != nil || !bytes.Equal(got, want[i]) {
				t.Fatalf("peer %d %s echo: %v", i, phase, err)
			}
		}
		t.Logf("%d independent TCP streams verified %s", len(peers), phase)
	}
	checkPeers("before-loss")
	for i := 0; i < 3; i++ {
		for _, c := range []net.Conn{c2, c3} {
			_ = c.SetDeadline(time.Now().Add(15 * time.Second))
			want := bytes.Repeat([]byte(fmt.Sprintf("mbd3-coexist-%d-", i)), 2048)
			want = append(want, bytes.Repeat(relayMarker, 32)...)
			if _, e := c.Write(want); e != nil {
				t.Fatal(e)
			}
			got := make([]byte, len(want))
			if _, e := io.ReadFull(c, got); e != nil || !bytes.Equal(got, want) {
				t.Fatalf("echo: %v", e)
			}
		}
	}
	sessionsMu.Lock()
	devices := map[string]int{}
	var origin *mbd3Origin
	for _, s := range sessions {
		devices[s.crypto.deviceID]++
		if s.crypto.deviceID == strings.Repeat("2", 32) {
			origin = s.mbd3
		}
	}
	sessionsMu.Unlock()
	if devices[strings.Repeat("1", 32)] != 1 || devices[strings.Repeat("2", 32)] != 1 {
		t.Fatalf("sessions did not coexist: %v", devices)
	}
	if origin == nil {
		t.Fatal("MBD3 origin missing")
	}
	origin.mu.Lock()
	peer := origin.peer
	origin.mu.Unlock()
	if peer == nil || peer.State() != aptcp.StateEstablished {
		t.Fatal("APTCP peer not established")
	}

	// A real authenticated preflight must not allocate a carrier or evict the
	// active logical session. Do this while both independent MBD3 TCPs are alive.
	sessionsMu.Lock()
	beforeActive := origin.activeID
	beforeCount := len(sessions)
	beforeOrigins := len(mbd3Origins)
	sessionsMu.Unlock()
	for i := 0; i < 2; i++ {
		initiator, e := noise.NewInitiator(psk, keys.Public, mboxwire.NoisePrologue("test-phone"), rand.Reader)
		if e != nil {
			t.Fatal(e)
		}
		device, e := hex.DecodeString(strings.Repeat("2", 32))
		if e != nil {
			t.Fatal(e)
		}
		payload := append([]byte("MBD3"), device...)
		payload = append(payload, 2, 'd', 'k', 'P')
		msg, _, _, e := initiator.WriteMessage(payload)
		if e != nil {
			t.Fatal(e)
		}
		body := append([]byte{byte(len("test-phone"))}, []byte("test-phone")...)
		body = append(body, msg...)
		envelope, e := mboxwire.EncodeHTTPEnvelope(body)
		if e != nil {
			t.Fatal(e)
		}
		resp, e := hs.Client().Post(hs.URL+basePath+camouflage.OpenPath, camouflage.ContentType, bytes.NewReader(envelope))
		if e != nil {
			t.Fatal(e)
		}
		raw, e := io.ReadAll(resp.Body)
		resp.Body.Close()
		if e != nil || resp.StatusCode != http.StatusOK {
			t.Fatalf("probe HTTP %d: %v", resp.StatusCode, e)
		}
		reply, e := mboxwire.DecodeHTTPEnvelope(raw)
		if e != nil {
			t.Fatal(e)
		}
		authenticated, _, _, e := initiator.ReadMessage(reply)
		if e != nil || len(authenticated) != 36 || string(authenticated[:4]) != "MBD3" {
			t.Fatal("probe Noise authentication failed")
		}
	}
	sessionsMu.Lock()
	unchanged := origin.activeID == beforeActive && len(sessions) == beforeCount && len(mbd3Origins) == beforeOrigins
	sessionsMu.Unlock()
	if !unchanged {
		t.Fatal("authenticated probe changed active sessions")
	}
	t.Log("MBD3 authenticated preflight did not allocate or replace sessions")
	var udpConn net.Conn
	var udpReader *bufio.Reader
	var udpID uint32
	var originalUDP *udpFlow
	if udpTest {
		var e error
		udpConn, e = net.DialTimeout("tcp", mbd3Listen, 2*time.Second)
		if e != nil {
			t.Fatal(e)
		}
		defer udpConn.Close()
		udpReader = mbd3OpenTestUDP(t, udpConn)
		mbd3UDPExchange(t, udpConn, udpReader, "before-switch")
		origin.logical.mu.Lock()
		for id, f := range origin.logical.udpFlows {
			udpID, originalUDP = id, f
		}
		origin.logical.mu.Unlock()
		if originalUDP == nil {
			t.Fatal("logical UDP association missing")
		}
		if gateways != nil {
			mbd3WaitDatagram(t, origin)
			mbd3UDPExchange(t, udpConn, udpReader, "initial-datagram")
		}
	}
	// Optional sustained traffic through both existing logical sessions before
	// the normal recovery/teardown assertions. Bound the offered load and use
	// fresh synthetic bytes; no external endpoints or production credentials.
	if os.Getenv("MBOX_MBD3_SOAK") == "1" {
		if !udpTest {
			t.Fatal("soak requires MBOX_MBD3_UDP=1")
		}
		started := time.Now()
		until := started.Add(5 * time.Minute)
		nextUDP := started
		want, got := make([]byte, 32<<10), make([]byte, 32<<10)
		var rounds, udpRounds int
		var echoed uint64
		for time.Now().Before(until) {
			for _, c := range []net.Conn{c2, c3} {
				if _, err := rand.Read(want); err != nil {
					t.Fatal(err)
				}
				if err := c.SetDeadline(time.Now().Add(15 * time.Second)); err != nil {
					t.Fatal(err)
				}
				if n, err := c.Write(want); err != nil || n != len(want) {
					t.Fatalf("soak write: %d bytes: %v", n, err)
				}
				if _, err := io.ReadFull(c, got); err != nil || !bytes.Equal(got, want) {
					t.Fatalf("soak echo mismatch: %v", err)
				}
				echoed += uint64(len(got))
			}
			rounds++
			if !time.Now().Before(nextUDP) {
				mbd3UDPExchange(t, udpConn, udpReader, fmt.Sprintf("soak-udp-%d", udpRounds))
				udpRounds++
				nextUDP = time.Now().Add(time.Second)
			}
			time.Sleep(50 * time.Millisecond)
		}
		if rounds < 100 || udpRounds < 100 {
			t.Fatalf("insufficient soak traffic: rounds=%d UDP=%d", rounds, udpRounds)
		}
		origin.logical.mu.Lock()
		sameUDP := origin.logical.udpFlows[udpID] == originalUDP
		origin.logical.mu.Unlock()
		if !sameUDP || originalUDP.closed.Load() || peer.State() != aptcp.StateEstablished {
			t.Fatal("logical association changed during soak")
		}
		t.Logf("MBD3 soak passed: elapsed=%s TCP rounds=%d echoed_bytes=%d UDP exchanges=%d", time.Since(started), rounds, echoed, udpRounds)
	}
	// Android removes the materialized files after initial authentication.
	// Prove the existing application TCP stream survives two new Noise carriers.
	if err := os.Remove(pskPath); err != nil {
		t.Fatal(err)
	}
	if err := os.Remove(pubPath); err != nil {
		t.Fatal(err)
	}
	originalID := append([]byte(nil), peer.SessionID()...)
	keyExhaustion := os.Getenv("MBOX_MBD3_KEY_EXHAUSTION") == "1"
	if keyExhaustion && gateways != nil {
		t.Fatal("run forced key exhaustion separately from gateway switching")
	}
	for round := 0; round < 2; round++ {
		sessionsMu.Lock()
		oldID := origin.activeID
		oldCarrier := sessions[oldID]
		sessionsMu.Unlock()
		if oldID == "" || oldCarrier == nil {
			t.Fatal("active carrier missing")
		}
		if gateways != nil {
			path := "HTTPS"
			if round == 1 {
				path = "QUIC"
			}
			gateways.selectPath(t, path)
		}
		if keyExhaustion && round == 0 {
			// Simulate reaching the send budget without encrypting many GiB.
			// The next nonempty DOWN must fail closed and drive normal recovery.
			// Keep the logical APTCP session and application TCP alive.
			oldCarrier.crypto.mu.Lock()
			oldCarrier.crypto.downNonce = noise.MaxTransportInvocations
			oldCarrier.crypto.mu.Unlock()
			t.Log("forced DOWN key exhaustion; waiting for normal carrier recovery")
		} else {
			closeSession(oldID)
		}
		// Force pending traffic, but do not reconnect the application's SOCKS TCP.
		if err := c3.SetDeadline(time.Now().Add(45 * time.Second)); err != nil {
			t.Fatal(err)
		}
		want := bytes.Repeat([]byte(fmt.Sprintf("carrier-loss-%d-", round)), 4096)
		if _, err := c3.Write(want); err != nil {
			t.Fatal(err)
		}
		checkPeers(fmt.Sprintf("during-recovery-%d", round+1))
		got := make([]byte, len(want))
		if _, err := io.ReadFull(c3, got); err != nil || !bytes.Equal(got, want) {
			t.Fatalf("TCP lost across carrier replacement: %v", err)
		}
		sessionsMu.Lock()
		newID := origin.activeID
		registered := mbd3Origins[origin.rootID] == origin
		sessionsMu.Unlock()
		if !registered || newID == "" || newID == oldID || !bytes.Equal(peer.SessionID(), originalID) || origin.srv.SessionsCount() != 1 {
			t.Fatal("logical APTCP identity changed")
		}
		if gateways != nil {
			t.Logf("MBD3 gateway path round %d switched through protected adapter doubles", round+1)
		}
		t.Logf("MBD3 carrier %d replaced, same application TCP and APTCP", round+1)
		if udpTest {
			mbd3UDPExchange(t, udpConn, udpReader, fmt.Sprintf("udp-after-%d", round))
			origin.logical.mu.Lock()
			same := origin.logical.udpFlows[udpID] == originalUDP
			origin.logical.mu.Unlock()
			if !same || originalUDP.closed.Load() {
				t.Fatal("UDP association replaced")
			}
			if gateways != nil && round == 1 {
				mbd3WaitDatagram(t, origin)
				mbd3UDPExchange(t, udpConn, udpReader, "resumed-datagram")
			}
			t.Logf("MBD3 UDP association preserved across carrier %d", round+1)
		}
	}
	// Closing MBD3 must release its APTCP peer, not the independent session.
	_ = c3.Close()
	stop3()
	stop3 = nil
	deadline := time.Now().Add(5 * time.Second)
	cleaned := false
	for time.Now().Before(deadline) {
		sessionsMu.Lock()
		independentOnly := len(sessions) == len(peers) && len(mbd3Origins) == len(peers)
		for _, s := range sessions {
			independentOnly = independentOnly && s.crypto.deviceID != strings.Repeat("2", 32) && devices[s.crypto.deviceID] == 1
		}
		sessionsMu.Unlock()
		if independentOnly && origin.ctx.Err() != nil && peer.State() == aptcp.StateClosed && origin.srv.SessionsCount() == 0 {
			cleaned = true
			break
		}
		time.Sleep(10 * time.Millisecond)
	}
	if !cleaned {
		t.Fatal("MBD3 teardown did not release its APTCP session independently")
	}
	checkPeers("after-stop")
	if err := c2.SetDeadline(time.Now().Add(15 * time.Second)); err != nil {
		t.Fatal(err)
	}
	want := []byte("independent TCP survives MBD3 shutdown")
	if _, err := c2.Write(want); err != nil {
		t.Fatal(err)
	}
	got := make([]byte, len(want))
	if _, err := io.ReadFull(c2, got); err != nil || !bytes.Equal(got, want) {
		t.Fatalf("independent echo after MBD3 shutdown: %v", err)
	}
	t.Log("MBD3 APTCP released; independent MBD3 TCP survived")
}
func serveMBD3TestSOCKS(c net.Conn) {
	defer c.Close()
	lifetime := 3 * time.Minute
	if os.Getenv("MBOX_MBD3_SOAK") == "1" {
		lifetime = 10 * time.Minute
	}
	_ = c.SetDeadline(time.Now().Add(lifetime))
	var hello [3]byte
	if _, e := io.ReadFull(c, hello[:]); e != nil || hello != [3]byte{5, 1, 0} {
		return
	}
	if _, e := c.Write([]byte{5, 0}); e != nil {
		return
	}
	var req [10]byte
	if _, e := io.ReadFull(c, req[:]); e != nil || req[0] != 5 || req[3] != 1 {
		return
	}
	if req[1] == 3 {
		mbd3ServeTestUDP(c)
		return
	}
	if req[1] != 1 {
		return
	}
	if _, e := c.Write([]byte{5, 0, 0, 1, 127, 0, 0, 1, 0, 0}); e != nil {
		return
	}
	_, _ = io.Copy(c, c)
}
func mbd3TestConnect(t *testing.T, c net.Conn) {
	t.Helper()
	_ = c.SetDeadline(time.Now().Add(15 * time.Second))
	if _, e := c.Write([]byte{5, 1, 0}); e != nil {
		t.Fatal(e)
	}
	var h [2]byte
	if _, e := io.ReadFull(c, h[:]); e != nil || h != [2]byte{5, 0} {
		t.Fatalf("greeting: %x %v", h, e)
	}
	if _, e := c.Write([]byte{5, 1, 0, 1, 127, 0, 0, 1, 0, 80}); e != nil {
		t.Fatal(e)
	}
	var reply [10]byte
	if _, e := io.ReadFull(c, reply[:]); e != nil || reply[1] != 0 {
		t.Fatalf("CONNECT: %x %v", reply, e)
	}
}
