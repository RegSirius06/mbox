package main

import (
	"bytes"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	mboxwire "github.com/RegSirius06/mbox/common/wire"
	"sync"

	controlmeta "github.com/RegSirius06/mbox/common/controlmeta"
	noise "github.com/RegSirius06/mbox/common/noise"
)

var (
	serverPrivFile      string
	serverStaticPrivate []byte
)

type cryptoState struct {
	probeOnly       bool
	resumeRoot      string
	resumeProof     [32]byte
	resumeEphemeral [32]byte
	controlKey      [32]byte
	up              *noise.CipherState // receive: client -> server
	down            *noise.CipherState // send: server -> client

	clientID    string
	accountID   string
	deviceID    string
	egressID    string
	authPSKHash [32]byte

	mu sync.Mutex

	lastUpCounter uint64
	downCounter   uint64
	downNonce     uint64
}

// Only routed MBD3 Noise OPEN is accepted.
// The route is inside the authenticated Noise handshake, not the URL.
func parseNoiseRoutePayload(payload []byte) (string, string, error) {
	if len(payload) < 4+16+1 || !bytes.Equal(payload[:4], []byte("MBD3")) {
		return "", "", errors.New("invalid routed Noise OPEN payload")
	}
	routeLen := int(payload[20])
	if routeLen < 1 || routeLen > 16 || len(payload) != 21+routeLen {
		return "", "", errors.New("invalid routed Noise OPEN payload")
	}
	route := string(payload[21:])
	if !mboxwire.ValidEgressID(route) {
		return "", "", errors.New("invalid routed Noise OPEN payload")
	}
	return hex.EncodeToString(payload[4:20]), route, nil
}

func serverHandshake(openBody []byte, sid string) (*cryptoState, []byte, error) {
	// Noise-only OPEN: [idLen:1][clientID][Noise NKpsk0 message1].
	if len(openBody) < 1+1+32+16 {
		return nil, nil, errors.New("open authentication failed")
	}
	idLen := int(openBody[0])
	if idLen < 1 || idLen > 63 || len(openBody) <= 1+idLen {
		return nil, nil, errors.New("open authentication failed")
	}
	clientID := string(openBody[1 : 1+idLen])
	if !mboxwire.ValidClientID(clientID) {
		return nil, nil, errors.New("open authentication failed")
	}
	policy, ok := getClientPolicy(clientID)
	if !ok || !clientPolicyActive(policy) || len(policy.PSK) != 32 {
		return nil, nil, errors.New("open authentication failed")
	}

	if len(serverStaticPrivate) != 32 {
		return nil, nil, errors.New("server static key unavailable")
	}
	hs, err := noise.NewResponder(policy.PSK, serverStaticPrivate, mboxwire.NoisePrologue(clientID), rand.Reader)
	if err != nil {
		return nil, nil, err
	}
	payload, _, _, err := hs.ReadMessage(openBody[1+idLen:])
	if err != nil {
		return nil, nil, errors.New("open authentication failed")
	}
	if len(payload) < 21 || !bytes.Equal(payload[:4], []byte("MBD3")) {
		return nil, nil, errors.New("unsupported Noise protocol")
	}
	var probeOnly bool
	var resumeRoot string
	var resumeProof, resumeEphemeral [32]byte
	routeEnd := 21 + int(payload[20])
	if len(payload) == routeEnd+1 && payload[routeEnd] == 'P' {
		probeOnly = true
		payload = payload[:routeEnd]
	} else if len(payload) == routeEnd+64 {
		resumeRoot = string(payload[routeEnd : routeEnd+32])
		if _, err := hex.DecodeString(resumeRoot); err != nil {
			return nil, nil, errors.New("invalid resume identity")
		}
		copy(resumeProof[:], payload[routeEnd+32:])
		copy(resumeEphemeral[:], openBody[1+idLen:1+idLen+32])
		payload = payload[:routeEnd]
	}
	deviceID, egressID, err := parseNoiseRoutePayload(payload)
	if err != nil {
		return nil, nil, errors.New("open authentication failed")
	}
	reply := append([]byte("MBD3"), []byte(sid)...)
	msg2, send, recv, err := hs.WriteMessage(reply)
	if err != nil {
		return nil, nil, err
	}
	if send == nil || recv == nil {
		return nil, nil, errors.New("Noise handshake did not split")
	}
	key, err := controlmeta.Derive(hs, sid)
	if err != nil {
		return nil, nil, err
	}
	return &cryptoState{probeOnly: probeOnly, resumeRoot: resumeRoot, resumeProof: resumeProof, resumeEphemeral: resumeEphemeral, controlKey: key, up: recv, down: send, clientID: clientID, accountID: policy.AccountID, deviceID: deviceID, egressID: egressID, authPSKHash: sha256.Sum256(policy.PSK)}, msg2, nil
}

func (c *cryptoState) openUp(sid string, record []byte) ([]byte, error) {
	counter, plain, err := mboxwire.OpenNoiseRecord(c.up, sid, mboxwire.DirectionUp, record)
	if err != nil {
		return nil, err
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	if counter <= c.lastUpCounter {
		return nil, errors.New("replayed/out-of-order upload record")
	}
	if counter != c.lastUpCounter+1 {
		return nil, errors.New("upload record gap")
	}
	c.lastUpCounter = counter
	return plain, nil
}

func (c *cryptoState) sealDown(sid string, plaintext []byte) ([]byte, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.downCounter == ^uint64(0) {
		return nil, errors.New("Noise record counter exhausted")
	}
	c.downCounter++
	rec, next, err := sealNoiseRecord(c.down, sid, mboxwire.DirectionDown, c.downCounter, c.downNonce, plaintext)
	if err != nil {
		c.downCounter--
		return nil, err
	}
	c.downNonce = next
	return rec, nil
}

func noiseRecordSizeUpperBound(plain int) int {
	if plain < 0 {
		return 0
	}
	minChunk := camouflage.NoiseChunkMinBytes
	if minChunk < 1024 {
		minChunk = 1024
	}
	chunks := (plain + minChunk - 1) / minChunk
	if chunks < 1 {
		chunks = 1
	}
	if chunks > mboxwire.MaxNoiseChunks {
		chunks = mboxwire.MaxNoiseChunks
	}
	return mboxwire.NoiseRecordHeader + plain + chunks*(2+16)
}

func redactedClientID(id string) string {
	s := sha256.Sum256([]byte(id))
	return fmt.Sprintf("client#%x", s[:6])
}

func redactedSessionID(id string) string {
	s := sha256.Sum256([]byte(id))
	return fmt.Sprintf("sid#%x", s[:4])
}

func sealNoiseRecord(c *noise.CipherState, sid string, direction byte, bundleCounter, firstNonce uint64, plain []byte) ([]byte, uint64, error) {
	return mboxwire.SealNoiseRecord(c, sid, direction, bundleCounter, firstNonce, plain, camouflage.NoiseChunkMinBytes, camouflage.NoiseChunkMaxBytes, false)
}
