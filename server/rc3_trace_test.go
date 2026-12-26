package main

import (
	"crypto/rand"
	"net"
	"strings"
	"testing"
	"time"

	"github.com/RegSirius06/mbox/common/controlmeta"
	"github.com/RegSirius06/mbox/common/mbd3"
	"github.com/RegSirius06/mbox/common/noise"
	"github.com/RegSirius06/mbox/common/wire"
)

// One honest principal and one resume, matching Reach.plan. Only rule names
// cross the test boundary. No key, transcript or session material is emitted.
func TestRC3Witness(t *testing.T) {
	oldP, oldK, oldL := clientPolicies, serverStaticPrivate, runtimeLimits
	oldO, oldS, oldR := mbd3Origins, sessions, sessionOpenRates
	defer func() {
		clientPolicies, serverStaticPrivate, runtimeLimits = oldP, oldK, oldL
		mbd3Origins, sessions, sessionOpenRates = oldO, oldS, oldR
	}()
	mbd3Origins, sessions, sessionOpenRates = map[string]*mbd3Origin{}, map[string]*session{}, map[string]rateWindow{}
	runtimeLimits.MaxSessionsGlobal, runtimeLimits.MaxSessionOpensPerMinute = 2, 10
	var trace []string
	emit := func(name string) { trace = append(trace, name) }
	keys, err := noise.GenerateKeypair(rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	serverStaticPrivate = keys.Private
	emit("ProvisionOrigin")
	const user = "witness"
	psk := make([]byte, 32)
	if _, err := rand.Read(psk); err != nil {
		t.Fatal(err)
	}
	clientPolicies = map[string]clientPolicy{user: {PSK: psk, MaxSessions: 2}}
	emit("Provision")
	const root = "0123456789abcdef0123456789abcdef"
	var origin *mbd3Origin
	var control [32]byte
	exchange := func(id string, resume bool) *session {
		t.Helper()
		hs, err := noise.NewInitiator(psk, keys.Public, wire.NoisePrologue(user), rand.Reader)
		if err != nil {
			t.Fatal(err)
		}
		msg, _, _, err := hs.WriteInitiatorMessage(func(ephemeral []byte) []byte {
			p := append([]byte("MBD3"), make([]byte, 16)...)
			p = append(p, 2, 'd', 'k')
			if resume {
				p = append(p, root...)
				p = append(p, mbd3.ResumeProof(control, root, ephemeral)...)
			}
			return p
		})
		if err != nil {
			t.Fatal(err)
		}
		if resume {
			emit("ClientResumeOpen")
		} else {
			emit("ClientOpen")
		}
		cs, reply, err := serverHandshake(append(append([]byte{byte(len(user))}, user...), msg...), id)
		if err != nil || cs.up == nil || cs.down == nil || cs.clientID != user {
			t.Fatal("handshake")
		}
		s := &session{crypto: cs, clientID: user, done: make(chan struct{})}
		if resume {
			emit("ServerResumeHandshake")
			cs.resumeProof[0] ^= 1
			if findMBD3Resume(s) != nil {
				t.Fatal("invalid proof accepted")
			}
			cs.resumeProof[0] ^= 1
			if findMBD3Resume(s) != origin {
				t.Fatal("root mismatch")
			}
			emit("ServerAuthorizeResume")
		} else {
			emit("ServerOpenHandshake")
			origin = &mbd3Origin{rootID: id, logical: s}
		}
		s.mbd3 = origin
		if !registerSession(id, s) {
			t.Fatal("registration refused")
		}
		if resume {
			emit("RegisterResumeCandidate")
		} else {
			emit("RegisterInitialRoot")
		}
		plain, up, down, err := hs.ReadMessage(reply)
		if err != nil || up == nil || down == nil || string(plain) != "MBD3"+id {
			t.Fatal("completion")
		}
		key, err := controlmeta.Derive(hs, id)
		if err != nil || key != cs.controlKey {
			t.Fatal("control mismatch")
		}
		if resume {
			if key == control {
				t.Fatal("carrier key reuse")
			}
			emit("ClientResumeComplete")
		} else {
			control = key
			emit("ClientComplete")
		}
		return s
	}
	initial := exchange(root, false)
	client, server := net.Pipe()
	defer client.Close()
	defer server.Close()
	client.SetDeadline(time.Now().Add(5 * time.Second))
	server.SetDeadline(time.Now().Add(5 * time.Second))
	bound := make(chan error, 1)
	sid := make([]byte, 16)
	if _, err = rand.Read(sid); err != nil {
		t.Fatal(err)
	}
	go func() { bound <- mbd3.Bind(client, control, sid, true) }()
	if err := mbd3.Bind(server, initial.crypto.controlKey, sid, false); err != nil {
		t.Fatal(err)
	}
	// The server read and authenticated the client's proof before its own write.
	emit("ClientBindProof")
	if !markMBD3Bound(origin) {
		t.Fatal("bind not reflected in registry")
	}
	emit("ServerBindProof")
	if err := <-bound; err != nil {
		t.Fatal(err)
	}
	emit("ClientBindAccept")
	candidate := exchange("1123456789abcdef0123456789abcdef", true)
	if origin.activeID != root || candidate.mbd3Generation <= initial.mbd3Generation {
		t.Fatal("premature promotion")
	}
	t.Log("RC3_RULES " + strings.Join(trace, " "))
}
