package main

// Association control stays in the reliable logical mux. Physical payload
// transport is changed by the supervisor only after authenticated recovery.
func (t *tunnel) setMBD3UDPCarrier(outer *tunnel) {
	if outer != nil {
		outer.mbd3UDPLogical.Store(t)
	}
	t.mbd3UDPCarrier.Store(outer)
}

func (t *tunnel) sendMBD3UDP(id uint32, wire []byte) {
	select {
	case <-t.done:
		return
	default:
	}
	t.wakeHealthForDemand()
	outer := t.mbd3UDPCarrier.Load()
	if outer == nil {
		return
	}
	select {
	case <-outer.done:
		return
	default:
	}
	if t.udpMode == "datagrams" {
		if outer.mbd3Path == "HTTPS" {
			return
		}
		outer.offerDatagramOnly(id, wire)
		return
	}
	if t.udpMode != "streams" {
		if outer.datagramLane.Load().Offer(id, wire) {
			return
		}
		outer.startDatagramLane()
	}
	// Existing bounded physical UP queue; no wait/retry on another generation.
	_ = outer.queue(id, frameUDPData, wire)
}
