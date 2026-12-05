package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"testing"

	"github.com/RegSirius06/mbox/common/mbd3"
	"github.com/RegSirius06/mbox/common/noise"
	mboxwire "github.com/RegSirius06/mbox/common/wire"
)

// Exercise the real OPEN parser and the root registry, not only the HMAC
// helper. Whole-message replay is deliberately allowed as a candidate; it
// cannot authenticate under the fresh responder's new transport key.
func TestMBD3ResumeWireBindingAndReplay(t *testing.T) {
	const id = "phone"
	const account = "account"
	const device = "00112233445566778899aabbccddeeff"
	const route = "dk"
	const rootID = "0123456789abcdef0123456789abcdef"
	const upstream = "127.0.0.1:2080"
	const carrier1 = "1123456789abcdef0123456789abcdef"
	const carrier2 = "2123456789abcdef0123456789abcdef"
	const carrier3 = "3123456789abcdef0123456789abcdef"

	psk := bytes.Repeat([]byte{0x3a}, 32)
	static := bytes.Repeat([]byte{0x2b}, 32)
	kp, err := noise.KeypairFromPrivate(static)
	if err != nil {
		t.Fatal(err)
	}
	oldPolicies, oldStatic := clientPolicies, serverStaticPrivate
	clientPolicies = map[string]clientPolicy{id: {PSK: psk, AccountID: account}}
	serverStaticPrivate = static
	defer func() { clientPolicies, serverStaticPrivate = oldPolicies, oldStatic }()

	rootKey := sha256.Sum256([]byte("synthetic root control key"))
	rootCrypto := &cryptoState{
		clientID: id, accountID: account, deviceID: device, egressID: route,
		authPSKHash: sha256.Sum256(psk), controlKey: rootKey,
	}
	root := &mbd3Origin{rootID: rootID, logical: &session{crypto: rootCrypto, upstreamAddr: upstream}, bound: true}
	sessionsMu.Lock()
	oldOrigins := mbd3Origins
	mbd3Origins = map[string]*mbd3Origin{rootID: root}
	sessionsMu.Unlock()
	defer func() { sessionsMu.Lock(); mbd3Origins = oldOrigins; sessionsMu.Unlock() }()

	build := func(fill byte, copied []byte) (*noise.Handshake, []byte, []byte) {
		t.Helper()
		hs, err := noise.NewInitiator(psk, kp.Public, mboxwire.NoisePrologue(id), bytes.NewReader(bytes.Repeat([]byte{fill}, 32)))
		if err != nil {
			t.Fatal(err)
		}
		var proof []byte
		msg, _, _, err := hs.WriteInitiatorMessage(func(ep []byte) []byte {
			proof = copied
			if proof == nil {
				proof = mbd3.ResumeProof(rootKey, rootID, ep)
			}
			raw, err := hex.DecodeString(device)
			if err != nil {
				t.Fatal(err)
			}
			payload := append([]byte("MBD3"), raw...)
			payload = append(payload, byte(len(route)))
			payload = append(payload, route...)
			payload = append(payload, rootID...)
			return append(payload, proof...)
		})
		if err != nil {
			t.Fatal(err)
		}
		body := append([]byte{byte(len(id))}, id...)
		return hs, append(body, msg...), proof
	}
	lookup := func(cs *cryptoState) *mbd3Origin {
		return findMBD3Resume(&session{crypto: cs, upstreamAddr: upstream})
	}

	hs, original, proof := build(0x44, nil)
	first, reply, err := serverHandshake(original, carrier1)
	if err != nil || lookup(first) != root {
		t.Fatalf("valid OPEN/RESUME failed: %v", err)
	}
	payload, send, _, err := hs.ReadMessage(reply)
	if err != nil || string(payload) != "MBD3"+carrier1 || send == nil {
		t.Fatalf("valid response failed: %v", err)
	}
	confirm, err := send.Seal(0, nil, []byte("confirm"))
	if err != nil {
		t.Fatal(err)
	}
	if clear, err := first.up.Open(0, nil, confirm); err != nil || string(clear) != "confirm" {
		t.Fatalf("honest confirmation failed: %v", err)
	}

	// A recorded capability is insufficient even when both long-term
	// credentials are available to construct a valid new first message.
	_, transplanted, _ := build(0x55, proof)
	other, _, err := serverHandshake(transplanted, carrier2)
	if err != nil {
		t.Fatalf("test must reach the root authorization check: %v", err)
	}
	if lookup(other) != nil {
		t.Fatal("recorded RESUME proof authorized a different ephemeral")
	}

	replayed, _, err := serverHandshake(original, carrier3)
	if err != nil || lookup(replayed) != root {
		t.Fatalf("whole OPEN replay should be only a candidate: %v", err)
	}
	if _, err := replayed.up.Open(0, nil, confirm); err == nil {
		t.Fatal("old confirmation authenticated on a fresh carrier")
	}
}
