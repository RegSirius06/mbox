package main

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestLegacyIDIsMetadataOnlyNotAnAuthenticationAlias(t *testing.T) {
	raw, err := json.Marshal(credentialFile{
		AuthHandle: "00112233445566778899aabbccddeeff",
		InternalID: "alice",
		LegacyID:   "alice",
		PSK:        strings.Repeat("42", 32),
	})
	if err != nil {
		t.Fatal(err)
	}
	decoded, policies, err := decodeCredentialFile(raw)
	if err != nil {
		t.Fatal(err)
	}
	if decoded.LegacyID != "alice" {
		t.Fatal("migration metadata lost")
	}
	if _, ok := policies[decoded.AuthHandle]; !ok {
		t.Fatal("opaque handle lost")
	}
	if _, ok := policies["alice"]; ok {
		t.Fatal("legacy authentication alias still active")
	}
	if len(policies) != 1 {
		t.Fatalf("unexpected authentication handles: %d", len(policies))
	}
}
