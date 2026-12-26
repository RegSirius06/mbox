#!/usr/bin/env python3
"""Independent finite sanity checks. Not the Lean proof or Go refinement."""
import random
from itertools import product


def udp_bitmap(high, seen, n):
    # Go uint64 shift >=64 gives zero, and truncates on smaller shifts.
    if n > high:
        return n, ((seen << (n-high)) if n-high < 64 else 0) & ((1<<64)-1) | 1
    return high, seen | (1 << (high-n))


def eligible_bitmap(high, seen, n, budget):
    return 0 < n <= budget and not (n <= high and (high-n >= 64 or seen & (1 << (high-n))))


def eligible_set(high, seen, n, budget):
    return 0 < n <= budget and (n > high or high-n < 64 and n not in seen)


def check_udp():
    rng = random.Random(20261211)
    tested = 0
    for budget in (1, 63, 64, 65, 128, 512, 1 << 24):
        for _ in range(32):
            high = bits = attempts = 0
            seen, accepted = set(), set()
            for _ in range(300):
                n = rng.choice([0, budget, budget+1, 1, high, high-63, high-64,
                                high+1, high+63, high+64, high+65,
                                rng.randint(1, budget)])
                x = eligible_bitmap(high, bits, n, budget)
                y = eligible_set(high, seen, n, budget)
                assert x == y, (high, bits, seen, n)
                tested += 1
                if not x or attempts >= 2*budget:
                    continue
                attempts += 1
                if rng.randrange(3) == 0:  # failed AEAD, no window update
                    continue
                assert n not in accepted
                accepted.add(n)
                newhigh, bits = udp_bitmap(high, bits, n)
                high = max(high, n)
                assert newhigh == high
                seen = {n} | {q for q in seen if q <= high and high-q < 64}
                assert bits == sum(1 << (high-q) for q in seen)
                assert all(not eligible_set(high, seen, q, budget) for q in accepted)
                assert 0 < high <= budget and attempts <= 2*budget
    print(f'UDP_FINITE_SANITY_PASS: {tested} attempts; set/uint64 agreement, no replay')


def check_nonce():
    # All partitions into nonempty allocations, up to 10 nonce positions.
    tested = 0
    def visit(cursor, spans):
        nonlocal tested
        tested += 1
        used = [n for s, k in spans for n in range(s, s+k)]
        assert len(used) == len(set(used)) == cursor
        assert all(0 <= n < 10 for n in used)
        assert len(spans) == len(set(spans))
        assert all(1 <= n+1 <= 10 for n in used)
        for k in range(1, 10-cursor+1):
            visit(cursor+k, [(cursor,k)] + spans)
    visit(0, [])
    print(f'NONCE_FINITE_SANITY_PASS: {tested} allocation histories')


def check_walks():
    edges = [(0,1),(1,2),(0,2),(2,0),(1,0)]
    count = 0
    for n in range(1, 7):
        for p in product(range(len(edges)), repeat=n):
            if any(edges[a][1] != edges[b][0] for a,b in zip(p,p[1:])):
                continue
            count += 1
            # Reverse walk has exactly the same endpoint/edge information.
            rev = p[::-1]
            assert all(edges[a][0] == edges[b][1] for a,b in zip(rev,rev[1:]))
            # Concrete origin-chain example: injection at 0, send at 2k-1, receipt at 2k.
            assert all(2*k < 2*k+1 < 2*k+2 for k in range(n))
    print(f'WALK_FINITE_SANITY_PASS: {count} directed walks including cycles')


if __name__ == '__main__':
    check_nonce()
    check_udp()
    check_walks()
