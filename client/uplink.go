package main

import (
	"context"
	"fmt"
	controlmeta "github.com/RegSirius06/mbox/common/controlmeta"
	"net/http"
	"net/url"
	"time"
)

func (t *tunnel) queue(streamID uint32, typ byte, payload []byte) error {
	if typ == frameOpen || typ == frameData || typ == frameUDPOpen {
		t.wakeHealthForDemand()
	}
	return t.queueUntil(streamID, typ, payload, nil)
}

// A nil deadline preserves ordinary stream backpressure. Health probes have
// a total deadline, including time spent waiting for space in the UP queue.
func (t *tunnel) queueUntil(streamID uint32, typ byte, payload []byte, deadline <-chan time.Time) error {
	return t.queueUntilContext(context.Background(), streamID, typ, payload, deadline)
}

func (t *tunnel) queueUntilContext(ctx context.Context, streamID uint32, typ byte, payload []byte, deadline <-chan time.Time) error {
	if len(payload) > maxFramePayload {
		return fmt.Errorf("frame payload too large: %d", len(payload))
	}
	f := frame(streamID, typ, payload)
	if len(f) > camouflage.UpMaxBytes {
		return fmt.Errorf("frame exceeds UP record limit")
	}
	for {
		t.upMu.Lock()
		select {
		case <-ctx.Done():
			t.upMu.Unlock()
			return ctx.Err()
		case <-t.done:
			t.upMu.Unlock()
			return fmt.Errorf("tunnel stopped")
		case <-deadline:
			t.upMu.Unlock()
			return fmt.Errorf("upload queue deadline exceeded")
		default:
		}
		// Keep UDP from filling the physical queue used by TCP/control.
		if typ == frameUDPData && t.mbd3UDPLogical.Load() != nil &&
			(t.upBytes+len(f) > 64*1024 || t.upBytes+len(f) > maxUpQueueBytes/4) {
			t.upMu.Unlock()
			return nil
		}
		per := t.upPerStream[streamID]
		if t.upBytes+len(f) <= maxUpQueueBytes && per+len(f) <= maxUpPerStreamQueueBytes {
			if len(t.upQueues[streamID]) == 0 {
				t.upOrder = append(t.upOrder, streamID)
			}
			t.upQueues[streamID] = append(t.upQueues[streamID], f)
			t.upBytes += len(f)
			t.upPerStream[streamID] = per + len(f)
			if typ == frameData {
				t.stats.upTCP.Add(uint64(len(payload)))
			}
			t.upMu.Unlock()
			select {
			case t.wake <- struct{}{}:
			default:
			}
			select {
			case t.downWake <- struct{}{}:
			default:
			}
			return nil
		}
		t.upMu.Unlock()
		// A UDP payload must never wait for TCP queue space in MBD3.
		// No retry on another carrier; congestion is ordinary UDP loss.
		if typ == frameUDPData && t.mbd3UDPLogical.Load() != nil {
			return nil
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-t.done:
			return fmt.Errorf("tunnel stopped")
		case <-deadline:
			return fmt.Errorf("upload queue deadline exceeded")
		case <-t.upSpace:
		}
	}
}

func (t *tunnel) takeUpload(limit int) []byte {
	if limit <= 0 {
		limit = camouflage.UpMaxBytes
	}
	t.upMu.Lock()
	defer t.upMu.Unlock()
	if t.upBytes == 0 || len(t.upOrder) == 0 {
		return nil
	}
	data := make([]byte, 0, limit)
	skipped, removed := 0, 0
	for len(t.upOrder) > 0 {
		sid := t.upOrder[0]
		t.upOrder = t.upOrder[1:]
		q := t.upQueues[sid]
		if len(q) == 0 {
			delete(t.upQueues, sid)
			delete(t.upPerStream, sid)
			continue
		}
		f := q[0]
		if len(data) > 0 && len(data)+len(f) > limit {
			t.upOrder = append(t.upOrder, sid)
			skipped++
			if skipped >= len(t.upOrder) {
				break
			}
			continue
		}
		if len(f) > limit {
			break
		}
		q[0] = nil
		q = q[1:]
		data = append(data, f...)
		t.upBytes -= len(f)
		t.upPerStream[sid] -= len(f)
		removed += len(f)
		skipped = 0
		if len(q) == 0 {
			delete(t.upQueues, sid)
			delete(t.upPerStream, sid)
		} else {
			t.upQueues[sid] = q
			t.upOrder = append(t.upOrder, sid)
		}
		if len(data) >= limit {
			break
		}
	}
	if removed > 0 {
		select {
		case t.upSpace <- struct{}{}:
		default:
		}
	}
	return data
}

func (t *tunnel) newDownRequestURL(raw string, includeMax bool) (string, uint64, error) {
	if t.crypto == nil {
		return "", 0, fmt.Errorf("no authenticated control session")
	}
	seq := t.downReqSeq.Add(1)
	u, err := url.Parse(raw)
	if err != nil {
		return "", 0, err
	}
	q := u.Query()
	q.Set("seq", fmt.Sprintf("%d", seq))
	ack := t.downAck.Load()
	q.Set("ack", fmt.Sprintf("%d", ack))
	if includeMax {
		q.Set("max", fmt.Sprintf("%d", randomBatchLimit(camouflage.DownMaxBytes)))
	}
	method := http.MethodPost
	if includeMax {
		method = http.MethodGet
	}
	purpose := "UP"
	if includeMax {
		purpose = "DOWN"
	}
	q.Set("cmac", controlmeta.Tag(t.crypto.controlKey, method, purpose, seq, ack, q.Get("max")))
	u.RawQuery = q.Encode()
	return u.String(), seq, nil
}

func (t *tunnel) uploader() {
	for {
		select {
		case <-t.done:
			return
		case <-t.wake:
		}
		for {
			plain := t.takeUpload(randomBatchLimit(camouflage.UpMaxBytes))
			if len(plain) == 0 {
				break
			}
			padded, err := padTransportPlaintext(plain)
			if err != nil {
				t.fail(fmt.Errorf("pad upload: %w", err))
				return
			}
			record, err := t.crypto.sealUp(t.sid, padded)
			if err != nil {
				t.fail(fmt.Errorf("encrypt upload: %w", err))
				return
			}
			upURL, _, err := t.newDownRequestURL(base+camouflage.UpPath+t.sid, false)
			if err != nil {
				t.fail(err)
				return
			}
			var failureSince time.Time
			retry := time.Duration(camouflage.Recovery.RetryMinMS) * time.Millisecond
			for {
				resp, status, reqErr := t.request("POST", upURL, record)
				if reqErr == nil && (status == http.StatusOK || status == http.StatusNoContent) {
					if status == http.StatusOK && len(resp) > 0 {
						if err := t.submitDownRecord(resp); err != nil {
							t.fail(err)
							return
						}
					}
					break
				}
				if failureSince.IsZero() {
					logHTTPFailure("UP", status, reqErr)
					t.wakeMBD3HealthOnFailure()
				}
				if reqErr == nil && (status == http.StatusNotFound || status == http.StatusGone) {
					t.fail(coreFailure{"UP_SESSION_LOST", fmt.Errorf("session lost: upload HTTP %d", status)})
					return
				}
				if failureSince.IsZero() {
					failureSince = time.Now()
				}
				var failure error
				if reqErr != nil {
					failure = reqErr
				} else {
					failure = fmt.Errorf("HTTP %d", status)
				}
				if time.Since(failureSince) >= time.Duration(camouflage.Recovery.FailureTimeoutMS)*time.Millisecond {
					t.fail(coreFailure{"UP_UNAVAILABLE", fmt.Errorf("upload unavailable: %w", failure)})
					return
				}
				timer := time.NewTimer(retry)
				select {
				case <-t.done:
					timer.Stop()
					return
				case <-timer.C:
				}
				retry *= 2
				max := time.Duration(camouflage.Recovery.RetryMaxMS) * time.Millisecond
				if retry > max {
					retry = max
				}
			}
		}
	}
}
