package originauth

// RequestSlots bounds in-flight requests across both classes. Short POSTs to
// the exact open path get a small reserve so long polls cannot fill every slot.
type RequestSlots struct {
	shared   chan struct{}
	reserved chan struct{}
}

func NewRequestSlots(limit int) RequestSlots {
	limit = max(1, limit)
	reserve := min(2, limit/8)
	return RequestSlots{make(chan struct{}, limit-reserve), make(chan struct{}, reserve)}
}

// Try never waits for a slot. The caller must defer the returned release.
func (s RequestSlots) Try(open bool) func() {
	if open {
		select {
		case s.reserved <- struct{}{}:
			return func() { <-s.reserved }
		default:
		}
	}
	select {
	case s.shared <- struct{}{}:
		return func() { <-s.shared }
	default:
		return nil
	}
}
