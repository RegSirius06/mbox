# RC2 UDP replay bitmap refinement

Anchor: 38c26743f70ad8b8c118eff1be0603c987f2349e.
Relevant implementation: common/dgram/record.go (Git blob
3da23b596fd95542826253a2e8a5d88b98ca0ca0, Record.Open).

The completed mesh foundation has a set-valued UDP window. Its previous
finite tests do not establish equivalence for all 64-bit masks. This module
imports the already checked RC2RecordInvariants, represents the actual
bitmap as BitVec 64, and proves the relationship with the abstract set.

The projection is `q <= high && high-q < 64 && bit(high-q)`. The older
branch ORs a single bit, the newer branch shifts with truncation and ORs
one. The replay gate uses the actual nonzero bitwise AND test. A shift of
64 or more drops all prior bits. The abstract state increments attempts
for accepted or failed authenticated verification, and unchanged rejection
steps preserve it. Authentication is a precondition/outcome of a step; no
claim of cryptographic validity is derived from the bitmap. The abstract
rejection is a stutter. Size checks and the verification-cap guard are not
modeled as authentication failures. A malformed packet is not counted as
an accepted record. The theorem covers mathematical histories of arbitrary
finite length, not just finite enumeration. The production uint64 bounds
specialization uses 2^24 message and 2*2^24 verification caps; arithmetic
outside those bounds and Go concurrency/ownership must be refined separately.

22 statements, including supporting lemmas and witnesses:
- fixed-width shift semantics and the mask test;
- replay-gate equivalence and exact successful/failed update projection;
- inductive projection of all finite runs into the verified set model;
- no replay acceptance, no duplicate acceptance, budget bounds;
- the 63/64 offset distinction and a reordered UDP witness.

The whole module must compile, produce all 22 named axiom reports, and use
only the permitted Lean core axioms. The earlier record model is recompiled
from its unchanged source with matching successful mesh-foundation evidence.
The prior graph module is not re-proved in this run. No Tamarin is invoked.
Run in the existing Ubuntu lab: `python3 run-udp-bitmap.py`.

This is a representation-level proof obligation, not executable Go
verification, not Noise key-interface composition, and not a deployed mesh
security theorem. No previously verified model, source or log is changed.
