#!/usr/bin/env python3
"""Finite exhaustive transition checks, NOT a proof of the Go implementation.
Network delivery is adversarial; cryptographic authenticity is idealized.
Only Python standard library is needed. Bounds are intentionally small.
"""
from collections import deque


def explore(name, initial, successors, invariant):
    seen = {initial}
    q = deque([initial])
    edges = 0
    while q:
        s = q.popleft()
        assert invariant(s), (name, s)
        for action, t in successors(s):
            edges += 1
            assert invariant(t), (name, action, s, t)
            if t not in seen:
                seen.add(t)
                q.append(t)
    print(f'PASS {name}: {len(seen)} states, {edges} transitions')


# One directional key; bundles have 1..3 chunks, cap=8, at most 4 bundles.
# Sent bundles are immutable. Every legitimate packet may be dropped, delayed,
# duplicated, reordered, or delivered with a failed authentication check.
# Receiver UP uses strict order, DOWN uses a bounded reorder window.
def records(mode):
    def steps(s):
        sent, delivered, pending = s
        if len(sent) < 4:
            for k in range(1, 4):
                if sum(sent) + k <= 8:
                    yield f'seal {k}', (sent+(k,), delivered, pending)
        for i in range(len(sent)):
            yield 'invalid tag', s
            if i < delivered or (mode == 'UP' and i != delivered):
                yield 'reject replay/gap', s
            elif mode == 'DOWN' and i-delivered > 2:
                yield 'reject beyond window', s
            else:
                p = pending | (1 << i)
                d = delivered
                while p & (1 << d):
                    p ^= 1 << d
                    d += 1
                assert d >= delivered
                yield f'deliver {i}', (sent, d, p)
        yield 'loss/delay', s
    def inv(s):
        sent, d, p = s
        n = 0
        used = set()
        for k in sent:
            new = set(range(n, n+k))
            if used & new:
                return False
            used |= new
            n += k
        return (n <= 8 and 0 <= d <= len(sent) and p >> len(sent) == 0
                and p & ((1 << (d+1))-1) == 0)
    explore('reliable '+mode, ((),0,0), steps, inv)


# One already bound root; generation 1 active initially. An OPEN can be
# replayed, allocating a candidate, but it does not yield fresh carrier keys.
# Candidates have idealized proof of possession/identity, and at most 3
# registered physical carriers. The actual Go locking and APTCP are not modeled.
def carriers():
    # next_generation, highest activated, active (0=detached), candidates,
    # closed; candidate pair is (generation, possesses_fresh_key).
    def steps(s):
        gen, high, active, candidates, closed = s
        yield 'wrong identity or root proof', s
        if closed:
            yield 'reopen closed root rejected', s
            return
        if gen < 5 and len(candidates) < 3:
            for auth in (False, True):
                yield ('valid OPEN' if auth else 'replayed OPEN'), (gen+1, high, active, candidates+((gen+1,auth),), False)
        for g, auth in candidates:
            rest = tuple(c for c in candidates if c[0] != g)
            yield 'detach candidate', (gen, high, 0 if active == g else active, rest, False)
            if not auth or g < high:
                yield 'activation rejected', s
            else:
                assert g >= high and auth
                kept = tuple(c for c in candidates if c[0] != active or active == g)
                yield 'authenticated activation', (gen, g, g, kept, False)
            if auth and g == active:
                yield 'authenticated close', (gen, high, 0, (), True)
    def inv(s):
        gen, high, active, candidates, closed = s
        return (1 <= high <= gen <= 5 and len(candidates) <= 3
                and len({g for g,_ in candidates}) == len(candidates)
                and all(1 <= g <= gen for g,_ in candidates)
                and (active == 0 or (active == high and (active,True) in candidates))
                and (not closed or (active == 0 and not candidates)))
    explore('bound root/carrier', (1,1,1,((1,True),),False), steps, inv)


# Replay-window algorithm mirrors the bitset update in common/dgram/record.go
# but with window 3 rather than 64; independently checked against an oracle.
def datagrams():
    W, MAX = 3, 6
    def steps(s):
        high, bits, ever = s
        for n in range(1, MAX+1):
            for authentic in (False, True):
                reject = n <= high and (high-n >= W or bits & (1 << (high-n)))
                accepted = authentic and not reject
                oracle = authentic and n not in ever and (n > high or high-n < W)
                assert accepted == oracle, (s,n,authentic)
                if not accepted:
                    yield 'rejected packet', s
                    continue
                if n > high:
                    yield 'accept higher', (n, ((bits << (n-high)) | 1) & ((1<<W)-1), ever | {n})
                else:
                    yield 'accept reordered', (high, bits | (1 << (high-n)), ever | {n})
    def inv(s):
        high, bits, ever = s
        expected = sum(1 << (high-n) for n in ever if high-n < W)
        return high == max(ever, default=0) and bits == expected
    explore('datagram replay window', (0,0,frozenset()), steps, inv)
    # Unique epoch allocation for a given directional split key: caller
    # consumes epoch even when accept is lost; receiver accepts only increasing.
    def ep_steps(s):
        tx, rx, used = s
        if tx < 4:
            yield 'consume next epoch', (tx+1,rx,used)
        for e in range(1,tx+1):
            yield 'invalid epoch tag', s
            if e <= rx:
                yield 'reject stale epoch', s
            else:
                assert e not in used
                yield 'accept epoch', (tx,e,used|{e})
    explore('datagram epoch allocation', (0,0,frozenset()), ep_steps,
            lambda s: 0 <= s[1] <= s[0] <= 4 and max(s[2],default=0) == s[1])


if __name__ == '__main__':
    records('UP')
    records('DOWN')
    carriers()
    datagrams()
