package main

import (
	"fmt"
	flowctl "github.com/RegSirius06/mbox/common/flowctl"
	"time"
)

const (
	maxFramePayload          = 64 * 1024
	streamInitialWindow      = flowctl.MaxCredit
	streamWriteQueueMaxBytes = streamInitialWindow
	upstreamWriteTimeout     = 15 * time.Second
	maxStreamCredit          = streamInitialWindow
)

// A full payload queue must still be able to convert a frame to a DOWN
// response. Hold back space for framing and padding.
func downOverheadReserve() int {
	if n := camouflage.PaddingRandomMaxBytes; n > 0 {
		return max(32<<10, n+2048)
	}
	for i, size := range camouflage.PaddingClasses {
		if size >= maxFramePayload+9+4 {
			if camouflage.PaddingExtraClassPercent > 0 && i+1 < len(camouflage.PaddingClasses) {
				size = camouflage.PaddingClasses[i+1]
			}
			return noiseRecordSizeUpperBound(size)
		}
	}
	return 128 << 10
}

func (s *session) reserveTraffic(n int, typ byte) bool {
	guard := downOverheadReserve()
	if typ == frameData || typ == frameUDPData {
		guard += maxFramePayload // WINDOW, PING and CLOSE
		// Logical control frames themselves travel as physical DATA.
		if s.mbd3 == nil || typ == frameUDPData {
			guard += maxFramePayload + 9
		}
	}
	if !reserveGlobalQueuedWithHeadroom(n, guard) {
		metricsCounters.queueBudgetRejects.Add(1)
		return false
	}
	return true
}

func reserveGlobalQueued(n int) bool {
	return reserveGlobalQueuedWithHeadroom(n, 0)
}

func reserveGlobalQueuedWithHeadroom(n, headroom int) bool {
	if n <= 0 {
		return true
	}
	for {
		old := globalQueuedBytes.Load()
		if old+int64(n)+int64(headroom) > int64(runtimeLimits.GlobalQueuedBytes) {
			return false
		}
		if globalQueuedBytes.CompareAndSwap(old, old+int64(n)) {
			return true
		}
	}
}
func releaseGlobalQueued(n int) {
	if n <= 0 {
		return
	}
	v := globalQueuedBytes.Add(-int64(n))
	if v < 0 {
		panic("negative global queued byte count")
	}
}
func (st *stream) addSendCredit(n int) error {
	if n <= 0 || n > maxStreamCredit {
		return fmt.Errorf("invalid send credit %d", n)
	}
	st.creditMu.Lock()
	defer st.creditMu.Unlock()
	if st.closed.Load() {
		return nil // a concurrent local close makes this WINDOW obsolete
	}
	if st.sendCredit+n > maxStreamCredit {
		return fmt.Errorf("stream credit overflow: have=%d add=%d", st.sendCredit, n)
	}
	st.sendCredit += n
	select {
	case st.creditWake <- struct{}{}:
	default:
	}
	return nil
}
func (st *stream) reserveSendCredit(max int, done <-chan struct{}) (int, bool) {
	for {
		st.creditMu.Lock()
		if st.closed.Load() {
			st.creditMu.Unlock()
			return 0, false
		}
		if st.sendCredit > 0 {
			n := st.sendCredit
			if n > max {
				n = max
			}
			st.sendCredit -= n
			st.creditMu.Unlock()
			return n, true
		}
		wake := st.creditWake
		st.creditMu.Unlock()
		select {
		case <-done:
			return 0, false
		case <-wake:
		}
	}
}
func (st *stream) refundSendCredit(n int) {
	if n <= 0 {
		return
	}
	st.creditMu.Lock()
	st.sendCredit += n
	if st.sendCredit > maxStreamCredit {
		st.sendCredit = maxStreamCredit
	}
	st.creditMu.Unlock()
	select {
	case st.creditWake <- struct{}{}:
	default:
	}
}
func (st *stream) grantPeerAllowance(n int) error {
	if n <= 0 || n > maxStreamCredit {
		return fmt.Errorf("invalid peer allowance %d", n)
	}
	st.creditMu.Lock()
	defer st.creditMu.Unlock()
	if st.recvAllowance+n > maxStreamCredit {
		return fmt.Errorf("peer allowance overflow: have=%d add=%d", st.recvAllowance, n)
	}
	st.recvAllowance += n
	return nil
}
func (st *stream) consumePeerAllowance(n int) error {
	if n < 0 {
		return fmt.Errorf("negative DATA size")
	}
	st.creditMu.Lock()
	defer st.creditMu.Unlock()
	if n > st.recvAllowance {
		return fmt.Errorf("stream flow-control violation: data=%d allowance=%d", n, st.recvAllowance)
	}
	st.recvAllowance -= n
	return nil
}
func (st *stream) rollbackPeerAllowance(n int) {
	if n <= 0 {
		return
	}
	st.creditMu.Lock()
	st.recvAllowance -= n
	if st.recvAllowance < 0 {
		panic("negative peer allowance")
	}
	st.creditMu.Unlock()
}
func (st *stream) wakeCreditWaiters() {
	select {
	case st.creditWake <- struct{}{}:
	default:
	}
}
