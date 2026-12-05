package noise

import "testing"

func TestVerificationBudgetCountsFailures(t *testing.T) {
	c, err := NewCipherState(make([]byte, 32))
	if err != nil {
		t.Fatal(err)
	}
	ct, err := c.Seal(0, nil, []byte("synthetic"))
	if err != nil {
		t.Fatal(err)
	}
	c.openAttempts = MaxTransportOpenAttempts - 1
	bad := append([]byte(nil), ct...)
	bad[0] ^= 1
	if _, err := c.Open(0, nil, bad); err == nil {
		t.Fatal("bad tag accepted")
	}
	if c.openAttempts != MaxTransportOpenAttempts {
		t.Fatal("failed verification did not consume budget")
	}
	if _, err := c.Open(0, nil, ct); err == nil {
		t.Fatal("verification budget bypassed")
	}
	if c.openAttempts != MaxTransportOpenAttempts {
		t.Fatal("budget not saturated")
	}
	if _, err := c.Seal(MaxTransportInvocations, nil, []byte("x")); err == nil {
		t.Fatal("seal exceeded budget")
	}
}
