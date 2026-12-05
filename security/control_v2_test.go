package security_test

import (
	"bytes"
	"crypto/hmac"
	"encoding/hex"
	"testing"

	"github.com/RegSirius06/mbox/common/controlmeta"
	"github.com/RegSirius06/mbox/common/mbd3"
	"github.com/RegSirius06/mbox/common/noise"
	"github.com/RegSirius06/mbox/common/wire"
)

const sid = "0123456789abcdef0123456789abcdef"

func TestControlV2AndResumeVector(t *testing.T) {
	psk, static := hash([]byte("proof/demo-psk")), hash([]byte("proof/demo-static"))
	kp, err := noise.KeypairFromPrivate(static)
	if err != nil {
		t.Fatal(err)
	}
	prologue := wire.NoisePrologue("demo-client")
	i, err := noise.NewInitiator(psk, kp.Public, prologue, bytes.NewReader(hash([]byte("proof/demo-x"))))
	if err != nil {
		t.Fatal(err)
	}
	r, err := noise.NewResponder(psk, static, prologue, bytes.NewReader(hash([]byte("proof/demo-y"))))
	if err != nil {
		t.Fatal(err)
	}
	if _, err := controlmeta.Derive(i, sid); err == nil {
		t.Fatal("premature control export")
	}
	if _, err := controlmeta.Derive(nil, sid); err == nil {
		t.Fatal("nil handshake")
	}
	payload := append([]byte("MBD3"), make([]byte, 16)...)
	payload = append(payload, 2, 'd', 'k')
	var ep []byte
	m1, _, _, err := i.WriteInitiatorMessage(func(e []byte) []byte { ep = append([]byte(nil), e...); return payload })
	if err != nil {
		t.Fatal(err)
	}
	if !bytes.Equal(ep, m1[:32]) {
		t.Fatal("callback received wrong ephemeral")
	}
	p, _, _, err := r.ReadMessage(m1)
	if err != nil || !bytes.Equal(p, payload) {
		t.Fatalf("OPEN: %v", err)
	}
	if _, err := controlmeta.Derive(r, sid); err == nil {
		t.Fatal("export after message one")
	}
	m2, _, _, err := r.WriteMessage([]byte("MBD3" + sid))
	if err != nil {
		t.Fatal(err)
	}
	if _, _, _, err = i.ReadMessage(m2); err != nil {
		t.Fatal(err)
	}
	a, err := controlmeta.Derive(i, sid)
	if err != nil {
		t.Fatal(err)
	}
	b, err := controlmeta.Derive(r, sid)
	if err != nil || a != b {
		t.Fatal("control agreement", err)
	}
	if hex.EncodeToString(a[:]) != "6bc8f0886113c14c1968b113e250a2d4f941b2f8da3a5b876fc4fecdc28188ce" {
		t.Fatal("independent control vector mismatch")
	}
	oldBinding := bindingAfterPSKDisclosure(psk, prologue, kp.Public, m1, m2)
	if !bytes.Equal(oldBinding, i.ChannelBinding()) {
		t.Fatal("independent transcript reconstruction")
	}
	old := mac(psk, []byte("MBOX-HTTP-CONTROL-V1\x00KEY\x00"), oldBinding, []byte(sid))
	var bad [32]byte
	copy(bad[:], old)
	if controlmeta.Verify(a, "GET", "DOWN", 1, 0, "", controlmeta.Tag(bad, "GET", "DOWN", 1, 0, "")) {
		t.Fatal("old formula authenticated")
	}
	tag := mbd3.ResumeProof(a, sid, ep)
	if hex.EncodeToString(tag) != "8c07a90652be4e2cc8d1f76330a009b68dcd1d44151bd87c51d1d22c0b2353a9" {
		t.Fatal("resume vector mismatch")
	}
	ep[0] ^= 1
	if hmac.Equal(tag, mbd3.ResumeProof(a, sid, ep)) {
		t.Fatal("resume accepted for different ephemeral")
	}
	if hmac.Equal(tag, mbd3.ResumeProof(a, "1123456789abcdef0123456789abcdef", m1[:32])) {
		t.Fatal("resume accepted for different root")
	}
	if mbd3.ResumeProof(a, sid, []byte{1}) != nil {
		t.Fatal("bad ephemeral length")
	}
	if other, err := controlmeta.Derive(i, "1123456789abcdef0123456789abcdef"); err != nil || other == a {
		t.Fatal("SID binding")
	}
	// Replaying the same first packet can obtain a different reply but not reuse
	// the old authenticated control request. No claim about pre-auth resource use.
	replay, err := noise.NewResponder(psk, static, prologue, bytes.NewReader(hash([]byte("proof/demo-z"))))
	if err != nil {
		t.Fatal(err)
	}
	if _, _, _, err = replay.ReadMessage(m1); err != nil {
		t.Fatal(err)
	}
	if _, _, _, err = replay.WriteMessage([]byte("MBD3" + sid)); err != nil {
		t.Fatal(err)
	}
	k, err := controlmeta.Derive(replay, sid)
	if err != nil || k == a {
		t.Fatal("replay key equality")
	}
	if controlmeta.Verify(k, "GET", "DOWN", 1, 0, "", controlmeta.Tag(a, "GET", "DOWN", 1, 0, "")) {
		t.Fatal("old tag accepted")
	}
}

func TestMixedProloguesRejected(t *testing.T) {
	psk, static := hash([]byte("proof/demo-psk")), hash([]byte("proof/demo-static"))
	kp, err := noise.KeypairFromPrivate(static)
	if err != nil {
		t.Fatal(err)
	}
	current := wire.NoisePrologue("demo-client")
	for _, old := range [][]byte{[]byte("MBOX3-NOISE\x00demo-client"), []byte("MBOX3-NOISE-CTRL2\x00demo-client")} {
		for _, pair := range [][2][]byte{{old, current}, {current, old}} {
			i, err := noise.NewInitiator(psk, kp.Public, pair[0], bytes.NewReader(hash([]byte("proof/demo-x"))))
			if err != nil {
				t.Fatal(err)
			}
			r, err := noise.NewResponder(psk, static, pair[1], nil)
			if err != nil {
				t.Fatal(err)
			}
			m, _, _, err := i.WriteMessage([]byte("OPEN"))
			if err != nil {
				t.Fatal(err)
			}
			if _, _, _, err := r.ReadMessage(m); err == nil {
				t.Fatal("mixed versions authenticated")
			}
		}
	}
}

func TestRecordKeyBudgetPreflight(t *testing.T) {
	c, err := noise.NewCipherState(make([]byte, 32))
	if err != nil {
		t.Fatal(err)
	}
	limit := noise.MaxTransportInvocations
	record, next, err := wire.SealNoiseRecord(c, sid, wire.DirectionUp, 1, limit-1, []byte("last"), 1024, 1024, true)
	if err != nil || next != limit {
		t.Fatalf("last nonce: %v", err)
	}
	if _, p, err := wire.OpenNoiseRecord(c, sid, wire.DirectionUp, record); err != nil || string(p) != "last" {
		t.Fatal("open last", err)
	}
	if _, _, err := wire.SealNoiseRecord(c, sid, wire.DirectionUp, 2, limit, []byte("x"), 1024, 1024, true); err == nil {
		t.Fatal("exhaustion accepted")
	}
	if _, _, err := wire.SealNoiseRecord(c, sid, wire.DirectionUp, 2, limit-1, make([]byte, 2048), 1024, 1024, true); err == nil {
		t.Fatal("partial bundle accepted")
	}
	if _, _, err := wire.SealNoiseRecord(c, sid, wire.DirectionUp, 2, ^uint64(0), []byte("x"), 1024, 1024, true); err == nil {
		t.Fatal("wrap accepted")
	}
}
