package dgram

import (
	"errors"
	"testing"
)

func TestDatagramKeyBudgets(t *testing.T) {
	const id = "0123456789abcdef0123456789abcdef"
	tx, err := NewRecordEpoch([32]byte{1}, id, "up", 1)
	if err != nil {
		t.Fatal(err)
	}
	rx, err := NewRecordEpoch([32]byte{1}, id, "up", 1)
	if err != nil {
		t.Fatal(err)
	}
	tx.next = maxCounter - 1
	packet, err := tx.Seal([]byte("last"))
	if err != nil {
		t.Fatal(err)
	}
	if _, err := tx.Seal([]byte("x")); !errors.Is(err, ErrKeyExhausted) {
		t.Fatal("seal did not exhaust", err)
	}
	rx.openAttempts = maxOpenAttempts - 1
	bad := append([]byte(nil), packet...)
	bad[len(bad)-1] ^= 1
	if _, err := rx.Open(bad); !errors.Is(err, ErrRecord) {
		t.Fatal("bad tag", err)
	}
	if rx.high != 0 || rx.seen != 0 || rx.openAttempts != maxOpenAttempts {
		t.Fatal("bad tag state/budget")
	}
	if _, err := rx.Open(packet); !errors.Is(err, ErrKeyExhausted) {
		t.Fatal("verification budget bypass", err)
	}
	tx2, err := NewRecordEpoch([32]byte{1}, id, "up", 2)
	if err != nil {
		t.Fatal(err)
	}
	rx2, err := NewRecordEpoch([32]byte{1}, id, "up", 2)
	if err != nil {
		t.Fatal(err)
	}
	fresh, err := tx2.Seal([]byte("fresh"))
	if err != nil {
		t.Fatal(err)
	}
	if p, err := rx2.Open(fresh); err != nil || string(p) != "fresh" {
		t.Fatal("new epoch failed", err)
	}
	if _, err := rx2.Open(fresh); !errors.Is(err, ErrRecord) {
		t.Fatal("replay accepted", err)
	}
}
