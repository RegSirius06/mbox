package main

import (
	"errors"
	"time"
)

// One local clock, in UTC seconds. Periods are fixed-length days, not calendar
// months. Epoch 0 means a private schedule anchored at activation or renewal.
const (
	accessDay        int64 = 86400
	maxAccessDays    int64 = 3650
	maxAccessCredits int64 = 100000
	maxAccessUnix    int64 = 253402300799 // 9999-12-31T23:59:59Z
)

// Immutable once published on an entry. This also makes an accessReport safe
// to encode after the mutex has been released.
type accessPeriod struct {
	Days    int64 `json:"days"`
	Anchor  int64 `json:"anchor"`
	Paid    bool  `json:"paid"`
	Auto    bool  `json:"auto"`
	Periods int64 `json:"periods"` // Includes the current period, if active.
	End     int64 `json:"end"`     // Exclusive. 0 is stopped even with credit.
}

// Full replacement, except omitted Periods preserves and converts credit.
// Replacing an active schedule never moves its current cutoff or resets usage.
type periodChange struct {
	Days    *int64 `json:"days"`
	Anchor  *int64 `json:"anchor"`
	Paid    *bool  `json:"paid"`
	Auto    *bool  `json:"auto"`
	Periods *int64 `json:"periods,omitempty"`
}

func (m *accessManager) unixTime() int64 {
	if m.now != nil {
		return m.now()
	}
	return time.Now().Unix()
}

func (s accessState) diskVersion() int {
	// An older Origin must reject a time-limited policy, never load it as
	// unlimited. Untimed entries retain their original on-disk format.
	if s.Period != nil {
		return 2
	}
	return 1
}

func (p accessPeriod) valid() bool {
	// Conversion from long to short periods can exceed the input credit
	// limit. Keep products in reprice strictly within int64 range.
	if p.Days < 1 || p.Days > maxAccessDays || p.Anchor < 0 || p.Anchor > maxAccessUnix ||
		p.End < 0 || p.End > maxAccessUnix || p.Periods < 0 || p.Periods > 1<<48 {
		return false
	}
	if p.End > 0 && p.Periods == 0 {
		return false
	}
	return p.Paid || (p.Periods <= 1 && (p.End == 0) == (p.Periods == 0))
}

func (p accessPeriod) firstEnd(now int64) int64 {
	step := p.Days * accessDay
	if p.Anchor == 0 {
		return now + step
	}
	return now + step - (now-p.Anchor)%step
}

func (p *accessPeriod) reprice(days int64) {
	if p.Paid && p.Days != days {
		var current int64
		if p.End != 0 {
			current = 1
		}
		p.Periods = current + ((p.Periods-current)*p.Days+days-1)/days
	}
	p.Days = days
}

// rollLocked settles missed windows in constant time, on the very first
// operation (query, admin command, new session, or existing stream/UDP data).
// The old entry stays in force if durable rollover fails. Caller holds e.mu.
func (m *accessManager) rollLocked(h string, e *accessEntry, now int64) error {
	old := e.state.Period
	if old == nil || old.End == 0 || now < old.End {
		return nil
	}
	p := *old
	step := p.Days * accessDay
	end := old.End + step
	if p.Anchor != 0 {
		// Changing a shared grid may leave the active cutoff out of phase.
		// Give the first renewal at least one full period before snapping
		// forward onto the new grid. Fixed alignment thereafter.
		end = p.firstEnd(end - 1)
	}
	elapsed := int64(1)
	if now >= end {
		extra := (now-end)/step + 1
		elapsed += extra
		end += extra * step
	}
	switch {
	case !p.Auto:
		p.Periods--
		p.End = 0
	case p.Paid && p.Periods <= elapsed:
		p.Periods, p.End = 0, 0
	default:
		if p.Paid {
			p.Periods -= elapsed
		}
		p.End = end
	}
	s := e.state
	s.Period, s.Used, s.Exhausted = &p, 0, false
	if err := m.save(h, s); err != nil {
		return err
	}
	e.state, e.reserved = s, 0
	return nil
}

func (s *accessState) editPeriod(c accessChange, now int64) (bool, error) {
	bad := errors.New("invalid period configuration")
	old := s.Period
	if c.PeriodDays != nil || c.PeriodAnchor != nil {
		if c.Period != nil ||
			(c.PeriodDays != nil && (*c.PeriodDays < 1 || *c.PeriodDays > maxAccessDays)) ||
			(c.PeriodAnchor != nil && (*c.PeriodAnchor < 0 || *c.PeriodAnchor > now)) {
			return false, bad
		}
		if old == nil {
			return false, nil
		}
		p := *old
		if c.PeriodDays != nil {
			p.reprice(*c.PeriodDays)
		}
		if c.PeriodAnchor != nil {
			p.Anchor = *c.PeriodAnchor
		}
		s.Period = &p
		return p != *old, nil
	}
	a := c.Period
	if a == nil {
		return false, nil
	}
	if a.Days == nil {
		return false, bad
	}
	if *a.Days == 0 {
		s.Period = nil
		return old != nil, nil
	}
	if *a.Days < 1 || *a.Days > maxAccessDays || a.Anchor == nil || *a.Anchor < 0 ||
		*a.Anchor > now || a.Paid == nil || a.Auto == nil {
		return false, bad
	}
	p := accessPeriod{Days: *a.Days, Anchor: *a.Anchor, Paid: *a.Paid, Auto: *a.Auto}
	if old != nil {
		p.End = old.End
	}
	switch {
	case a.Periods != nil:
		if *a.Periods < 0 || *a.Periods > maxAccessCredits || (!p.Paid && *a.Periods > 1) {
			return false, bad
		}
		p.Periods = *a.Periods
		if p.Periods == 0 {
			p.End = 0
		} else if p.End == 0 {
			p.End = p.firstEnd(now)
		}
	case p.Paid:
		if old == nil || !old.Paid {
			return false, errors.New("set initial paid balance")
		}
		p.Periods, p.Days = old.Periods, old.Days
		p.reprice(*a.Days)
	case old == nil || old.Paid:
		p.Periods = 1
		if p.End == 0 {
			p.End = p.firstEnd(now)
		}
	default:
		p.Periods = old.Periods
	}
	s.Period = &p
	return old == nil || p != *old, nil
}
