#!/usr/bin/env python3
"""Finite independent sanity check, NOT a proof of Lean or the Go implementation."""
from collections import deque
from dataclasses import dataclass, replace

@dataclass(frozen=True)
class State:
    allocated: int
    watermark: int
    bound: bool
    closed: bool
    live: frozenset[int]

initial = State(1,1,False,False,frozenset({1}))

def can_activate(s,g):
    return not s.closed and g in s.live and s.watermark <= g

def current(s,g):
    return not s.closed and g in s.live and g == s.watermark

def activate(s,g):
    return replace(s, watermark=g, live=(s.live-{s.watermark})|{g})

def steps(s,cap):
    yield 'reject',s
    if not s.closed:
        yield 'bind',replace(s,bound=True)
        if s.bound and s.allocated < cap:
            yield 'register',replace(s,allocated=s.allocated+1,live=s.live|{s.allocated+1})
        for g in s.live:
            yield 'down',s
            if can_activate(s,g):
                yield f'activate {g}',activate(s,g)
    for g in range(1,cap+1):
        yield f'remove {g}',replace(s,live=s.live-{g})
    yield 'stop',replace(s,closed=True,live=frozenset())

def check(cap):
    visited={initial}; queue=deque([initial]); edges=0
    while queue:
        s=queue.popleft()
        assert s.watermark <= s.allocated
        assert all(g <= s.allocated for g in s.live)
        assert sum(current(s,g) for g in s.live)<=1
        assert not s.closed or not s.live
        for label,t in steps(s,cap):
            edges+=1
            assert s.allocated<=t.allocated and s.watermark<=t.watermark
            assert not s.closed or t.closed
            assert not any(g<=s.allocated and g not in s.live for g in t.live)
            if label.startswith('activate'):
                g=t.watermark
                assert current(t,g)
                if s.watermark < g:
                    assert s.watermark not in t.live
                else:
                    assert t.live==s.live
            elif label=='register':
                assert s.watermark==t.watermark
                assert all(current(t,g) for g in s.live if current(s,g))
            elif label.startswith('remove'):
                assert s.watermark==t.watermark
            elif label=='down':
                assert s==t
            if t not in visited:
                visited.add(t); queue.append(t)
    p=State(3,1,True,False,frozenset({1,2,3}))
    assert p in visited and can_activate(p,2)
    a=activate(p,2)
    assert a in visited and can_activate(a,3) and ('down',a) in list(steps(a,cap))
    print(f'FINITE_SANITY_PASS: allocation cap={cap}; states={len(visited)}; transitions={edges}')

if __name__=='__main__':
    check(8)
