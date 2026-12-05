package main

import "testing"

func TestBuildOpenRefusesAbsentDeviceOrExitBeforeCredentialRead(t *testing.T) {
	oldClient, oldExit := clientID, egressID
	defer func() { clientID, egressID = oldClient, oldExit }()
	clientID = "phone"
	for _, tc := range []struct{ device, route string }{
		{"", "dk"},
		{"00112233445566778899aabbccddeeff", ""},
		{"broken", "dk"},
		{"00112233445566778899aabbccddeeff", "not/valid"},
	} {
		egressID = tc.route
		if _, _, err := buildOpenRequestWithKeys(tc.device, nil, nil, "", [32]byte{}, false); err == nil || err.Error() != "explicit device ID and egress ID are required" {
			t.Fatalf("accepted invalid device/route: %q %q", tc.device, tc.route)
		}
	}
}
