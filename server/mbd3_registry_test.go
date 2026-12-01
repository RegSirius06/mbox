package main

import (
	"github.com/RegSirius06/mbox/common/mbd3"
	"testing"
)

func TestMBD3ResumeAuthorizationAndGeneration(t *testing.T) {
	rootID := "0123456789abcdef0123456789abcdef"
	cs := &cryptoState{protocol: "MBD3", clientID: "auth", accountID: "account", deviceID: "device", egressID: "dk"}
	cs.controlKey[0] = 1
	cs.authPSKHash[0] = 2
	logical := &session{crypto: cs, upstreamAddr: "127.0.0.1:2080"}
	m := &mbd3Origin{rootID: rootID, logical: logical, bound: true}
	sessionsMu.Lock()
	oldOrigins, oldSessions := mbd3Origins, sessions
	mbd3Origins = map[string]*mbd3Origin{rootID: m}
	sessions = map[string]*session{}
	sessionsMu.Unlock()
	defer func() { sessionsMu.Lock(); mbd3Origins, sessions = oldOrigins, oldSessions; sessionsMu.Unlock() }()
	good := &cryptoState{protocol: "MBD3", clientID: cs.clientID, accountID: cs.accountID, deviceID: cs.deviceID, egressID: cs.egressID, authPSKHash: cs.authPSKHash, resumeRoot: rootID}
	copy(good.resumeProof[:], mbd3.Proof(cs.controlKey, []byte(rootID), "carrier-resume"))
	if findMBD3Resume(&session{crypto: good, upstreamAddr: logical.upstreamAddr}) != m {
		t.Fatal("valid resume refused")
	}
	for _, field := range []string{"client", "account", "device", "egress", "psk", "proof", "root", "upstream"} {
		bad := &cryptoState{protocol: good.protocol, clientID: good.clientID, accountID: good.accountID, deviceID: good.deviceID, egressID: good.egressID, authPSKHash: good.authPSKHash, resumeRoot: good.resumeRoot, resumeProof: good.resumeProof}
		s := &session{crypto: bad, upstreamAddr: logical.upstreamAddr}
		switch field {
		case "client":
			bad.clientID = "other"
		case "account":
			bad.accountID = "other"
		case "device":
			bad.deviceID = "other"
		case "egress":
			bad.egressID = "kz"
		case "psk":
			bad.authPSKHash[0] ^= 1
		case "proof":
			bad.resumeProof[0] ^= 1
		case "root":
			bad.resumeRoot = "other"
		case "upstream":
			s.upstreamAddr = "127.0.0.1:2081"
		}
		if findMBD3Resume(s) != nil {
			t.Fatalf("accepted wrong %s", field)
		}
	}
	a := &session{mbd3: m, mbd3CarrierID: "a", mbd3Generation: 1}
	b := &session{mbd3: m, mbd3CarrierID: "b", mbd3Generation: 2}
	sessionsMu.Lock()
	sessions["a"], sessions["b"] = a, b
	sessionsMu.Unlock()
	m.activateMu.Lock()
	defer m.activateMu.Unlock()
	if !activateMBD3Carrier(b) || activateMBD3Carrier(a) {
		t.Fatal("generation rollback accepted")
	}
}
