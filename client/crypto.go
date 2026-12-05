package main

import (
	"crypto/rand"
	"encoding/hex"
	"errors"
	"fmt"
	mboxwire "github.com/RegSirius06/mbox/common/wire"
	"sync"

	controlmeta "github.com/RegSirius06/mbox/common/controlmeta"
	"github.com/RegSirius06/mbox/common/mbd3"
	noise "github.com/RegSirius06/mbox/common/noise"
)

var (
	pskFile       string
	serverPubFile string
)

type cryptoState struct {
	controlKey [32]byte
	up         *noise.CipherState
	down       *noise.CipherState

	mu sync.Mutex

	upCounter uint64
	upNonce   uint64
}

func validDeviceID(id string) bool {
	if len(id) != 32 {
		return false
	}
	_, err := hex.DecodeString(id)
	return err == nil
}

func buildOpenRequestWithKeys(openDeviceID string, psk, serverPub []byte, root string, rootKey [32]byte, probe bool) ([]byte, *noise.Handshake, error) {
	if !mboxwire.ValidClientID(clientID) {
		return nil, nil, fmt.Errorf("Noise-only MBox requires valid client_id")
	}
	if !validDeviceID(openDeviceID) || !mboxwire.ValidEgressID(egressID) {
		return nil, nil, errors.New("explicit device ID and egress ID are required")
	}
	hs, err := noise.NewInitiator(psk, serverPub, mboxwire.NoisePrologue(clientID), rand.Reader)
	if err != nil {
		return nil, nil, err
	}
	deviceRaw, err := hex.DecodeString(openDeviceID)
	if err != nil {
		return nil, nil, errors.New("invalid device ID")
	}
	payload := append([]byte("MBD3"), deviceRaw...)
	payload = append(payload, byte(len(egressID)))
	payload = append(payload, []byte(egressID)...)
	if (root != "" && probe) || (root != "" && !validDeviceID(root)) {
		return nil, nil, errors.New("invalid carrier resume")
	}
	if probe {
		payload = append(payload, 'P')
	}
	msg1, _, _, err := hs.WriteInitiatorMessage(func(ephemeral []byte) []byte {
		if root != "" {
			payload = append(payload, root...)
			payload = append(payload, mbd3.ResumeProof(rootKey, root, ephemeral)...)
		}
		return payload
	})
	if err != nil {
		return nil, nil, err
	}
	body := make([]byte, 1+len(clientID)+len(msg1))
	body[0] = byte(len(clientID))
	copy(body[1:], clientID)
	copy(body[1+len(clientID):], msg1)
	return body, hs, nil
}

func finishClientHandshake(hs *noise.Handshake, response []byte) (*cryptoState, string, error) {
	payload, send, recv, err := hs.ReadMessage(response)
	if err != nil {
		return nil, "", fmt.Errorf("Noise NKpsk0 response: %w", err)
	}
	if send == nil || recv == nil {
		return nil, "", errors.New("Noise handshake did not split")
	}
	if len(payload) != 36 || string(payload[:4]) != "MBD3" {
		return nil, "", errors.New("MBD3 authenticated version reply rejected")
	}
	payload = payload[4:]
	sid := string(payload)
	if len(sid) != 32 {
		return nil, "", fmt.Errorf("invalid authenticated session id length %d", len(sid))
	}
	if _, err := hex.DecodeString(sid); err != nil {
		return nil, "", errors.New("invalid authenticated session id")
	}
	key, err := controlmeta.Derive(hs, sid)
	if err != nil {
		return nil, "", err
	}
	return &cryptoState{up: send, down: recv, controlKey: key}, sid, nil
}

func (c *cryptoState) sealUp(sid string, plaintext []byte) ([]byte, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.upCounter == ^uint64(0) {
		return nil, errors.New("Noise record counter exhausted")
	}
	c.upCounter++
	rec, next, err := sealNoiseRecord(c.up, sid, mboxwire.DirectionUp, c.upCounter, c.upNonce, plaintext)
	if err != nil {
		c.upCounter--
		return nil, err
	}
	c.upNonce = next
	return rec, nil
}

func (c *cryptoState) openDown(sid string, record []byte) (uint64, []byte, error) {
	return mboxwire.OpenNoiseRecord(c.down, sid, mboxwire.DirectionDown, record)
}

func sealNoiseRecord(c *noise.CipherState, sid string, direction byte, bundleCounter, firstNonce uint64, plain []byte) ([]byte, uint64, error) {
	return mboxwire.SealNoiseRecord(c, sid, direction, bundleCounter, firstNonce, plain, camouflage.NoiseChunkMinBytes, camouflage.NoiseChunkMaxBytes, deterministicTransport)
}
