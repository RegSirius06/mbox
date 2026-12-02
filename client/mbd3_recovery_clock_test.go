package main

import (
	"testing"
	"time"
)

func TestMBD3RecoveryWallBudget(t *testing.T) {
	start := mbd3WallNow()
	end := start.Add(mbd3RecoveryDuration)
	if got := end.Sub(start); got != 1720*time.Second {
		t.Fatal(got)
	}
	if !mbd3Earlier(end.Add(time.Minute), end).Equal(end) {
		t.Fatal("budget exceeded")
	}
	if !mbd3Earlier(start, end).Equal(start) {
		t.Fatal("wrong window")
	}
	if mbd3ResumeRejectLimit != 3 {
		t.Fatal("resume rejection budget changed")
	}
}
