// Regression evidence using public APIs of the actual MBox Go packages.
// Public independent Noise test vector.
package security_test

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"testing"

	"github.com/RegSirius06/mbox/common/noise"
)

func mac(key []byte, parts ...[]byte) []byte {
	h := hmac.New(sha256.New, key)
	for _, part := range parts {
		h.Write(part)
	}
	return h.Sum(nil)
}

func hash(parts ...[]byte) []byte {
	h := sha256.New()
	for _, part := range parts {
		h.Write(part)
	}
	return h.Sum(nil)
}

func bindingAfterPSKDisclosure(psk, prologue, staticPub, m1, m2 []byte) []byte {
	p := []byte(noise.ProtocolName)
	if len(p) > 32 {
		p = hash(p)
	} else {
		p = append(p, make([]byte, 32-len(p))...)
	}
	prk := mac(p, psk)
	first := mac(prk, []byte{1})
	tempH := mac(prk, first, []byte{2})
	h := hash(hash(p, prologue), staticPub)
	h = hash(h, tempH)
	for _, b := range [][]byte{m1[:32], m1[32:], m2[:32], m2[32:]} {
		h = hash(h, b)
	}
	return h
}

func fromHex(t *testing.T, s string) []byte {
	t.Helper()
	b, err := hex.DecodeString(s)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

type exchange struct {
	m1, m2, binding                []byte
	up, down, serverUp, serverDown *noise.CipherState
}

func performHandshake(t *testing.T, psk, staticPriv, prologue, payload1, payload2, clientE, serverE []byte) exchange {
	t.Helper()
	kp, err := noise.KeypairFromPrivate(staticPriv)
	if err != nil {
		t.Fatal(err)
	}
	i, err := noise.NewInitiator(psk, kp.Public, prologue, bytes.NewReader(clientE))
	if err != nil {
		t.Fatal(err)
	}
	r, err := noise.NewResponder(psk, staticPriv, prologue, bytes.NewReader(serverE))
	if err != nil {
		t.Fatal(err)
	}
	m1, _, _, err := i.WriteMessage(payload1)
	if err != nil {
		t.Fatal(err)
	}
	got1, _, _, err := r.ReadMessage(m1)
	if err != nil || !bytes.Equal(got1, payload1) {
		t.Fatalf("first message: %v", err)
	}
	m2, rs, rr, err := r.WriteMessage(payload2)
	if err != nil {
		t.Fatal(err)
	}
	got2, is, ir, err := i.ReadMessage(m2)
	if err != nil || !bytes.Equal(got2, payload2) {
		t.Fatalf("second message: %v", err)
	}
	if !bytes.Equal(i.ChannelBinding(), r.ChannelBinding()) {
		t.Fatal("binding mismatch")
	}
	return exchange{m1, m2, i.ChannelBinding(), is, ir, rr, rs}
}

func TestPinnedNoisePublicVector(t *testing.T) {
	psk := fromHex(t, "54686973206973206d7920417573747269616e20706572737065637469766521")
	s := fromHex(t, "4a3acbfdb163dec651dfa3194dece676d437029c62a408b4c5ea9114246e4893")
	x := fromHex(t, "893e28b9dc6ca8d611ab664754b8ceb7bac5117349a4439a6b0569da977c464a")
	y := fromHex(t, "bbdb4cdbd309f1a1f2e1456967fe288cadd6f712d65dc7b7793d5e63da6b375b")
	e := performHandshake(t, psk, s, []byte("John Galt"), []byte("Ludwig von Mises"), []byte("Murray Rothbard"), x, y)
	checks := []struct {
		got  []byte
		want string
	}{
		{e.m1, "ca35def5ae56cec33dc2036731ab14896bc4c75dbb07a61f879f8e3afa4c7944052cffc8d5cdfaed3f9ca0a86c406cf58d24cfc3cec1af5060fd25c4e8a5ac04"},
		{e.m2, "95ebc60d2b1fa672c1f46a8aa265ef51bfe38e7ccb39ec5be34069f144808843afd57077a1747b71254c19bd798c87ac61a2d4808a30a1372f81b2cb4d85f6"},
		{e.binding, "c9855b6c52aeba6b7d07097d260e058ea90e85fa810c0c3e2ec3869f3f4319c9"},
	}
	for _, c := range checks {
		if hex.EncodeToString(c.got) != c.want {
			t.Fatal("vector mismatch")
		}
	}
	up, err := e.up.Seal(0, nil, []byte("F. A. Hayek"))
	if err != nil {
		t.Fatal(err)
	}
	down, err := e.serverDown.Seal(0, nil, []byte("Carl Menger"))
	if err != nil {
		t.Fatal(err)
	}
	if hex.EncodeToString(up) != "0ed5fabce6ef0ded315c4f213c51ea1e89be89f86c5dc98e50d15d" || hex.EncodeToString(down) != "ba3cbc8800e6eb1b585269dca0f00fdc21f830eb1a497589215f7f" {
		t.Fatal("transport vector mismatch")
	}
	if p, err := e.serverUp.Open(0, nil, up); err != nil || string(p) != "F. A. Hayek" {
		t.Fatal("UP decrypt mismatch")
	}
	if p, err := e.down.Open(0, nil, down); err != nil || string(p) != "Carl Menger" {
		t.Fatal("DOWN decrypt mismatch")
	}
}
