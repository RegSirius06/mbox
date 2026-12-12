# MBox RC2 authenticated delivery and UDP epoch composition

Research anchor: `38c26743f70ad8b8c118eff1be0603c987f2349e`.
This adds a Lean module and a runner only, without modifying any previous
model, theorem, proof log, or production source.

## Evidence and contracts

The data-plane Tamarin model with SHA256
`8bd4f40d071b9a4334545d3aca1209d26830bb5453fe97ac6048978ddfccbd87`
was checked separately: fifteen lemmas, including ten universal statements
and five existential witnesses. Its `UDPVerified` and `ReliableVerified`
origin formulas concern ideal authentication, not replay-gated delivery.
The latter concerns a single ideal authenticated chunk. The bitmap proof
establishes no repeated successful acceptance under one receiver context.

The new model labels each successful receipt with its counter, exact
metadata/payload, verification-event index and delivery-event index. It
constructs the bitmap transition and receipt together, rather than matching
an unrelated list of cryptographic verifications with an unrelated list of
counters. Each labelled history projects by induction to the earlier
machine-checked receiver model. A scope-specific `Contract` is precisely a
conditional origin formula: verified exact tuple implies a prior send or
prior applicable key disclosure. For UDP, the tuple must preserve
(root, SID, direction, epoch, split key, exporter, epoch key, nonce, payload).
The receiver counter is that nonce. The reveal exception comprises precisely
the split-key, exporter, or epoch-key disclosures in the Tamarin formula.

For reliable bundles, the complete authenticated header and key scope must
be preserved, along with chunk index, ciphertext length, nonce and chunk
content. The assembly theorem reconstructs the original nonempty complete
bundle from per-chunk origins in a uniquely allocated header scope. A
concrete projection from individual `ReliableSent`/`ReliableVerified`
actions to these indexed bundle events remains an explicit obligation.
It is not justified by a simple equality of opaque metadata atoms alone.
The reliable origin theorem uses the complete-bundle contract; it does not
assert that it follows automatically from the existing Tamarin chunk lemma.

## Delivery results

For each finite labelled receiver run, all committed receipts have the exact
prior verification, delivery timestamps are locally chronological, and
counter histories are duplicate-free. Under the origin contract and no
relevant key disclosure before delivery, the exact receipt originates from
an earlier send. The UDP gate rejects all previously committed counters.
The reliable counter prefix is contiguous, with exactly one receipt for each
accepted counter. The scope lift uses the earlier `Scope E` type (including
logical link lifetime, carrier, direction and lane). It assumes one receiver
history per scope and ideal key separation. Equal numerical counters under
different keys are allowed. Nothing here proves exactly-once application
side effects, logical APTCP stream resumption or exactly-once delivery of the
same logical payload across different physical carriers.

## UDP epochs

Actual source, at the anchor above:
- `client/datagram_lane.go` blob `0460cb78b18bb146f4c28d164b1a45e82991bcd3`: increment
  `datagramEpoch` under `datagramMu` before trying a lane; consume an epoch
  even if dial/attach/accept fails; cap at 4096.
- `server/datagram_lane.go` blob `dd71ecb91be209be4ef3231175d924f3d20896c6`: after
  proof verification, under `s.mu`, refuse a closed session or an epoch not
  greater than the previously consumed one; consume it before sending the
  accept proof. Recheck the epoch before installing the lane. The temporary
  creation of `Record` objects before the lock is not a successful ownership
  event. A proof about usable record state must establish that distinction.
- `common/dgram/record.go` blob `3da23b596fd95542826253a2e8a5d88b98ca0ca0`:
  the epoch is part of the key-derivation scope; counter state starts fresh.

The monotone ledger proves a nonzero bounded, duplicate-free consumption
history, permanent rejection of consumed epochs, and no retry of a consumed
epoch after a lost accept. Client +1 and server gaps are both represented.
This is a per-endpoint, per-carrier abstraction. It does NOT prove that every
usable record object in the Go execution has one unique consume event, that
all concurrent lane replacement paths preserve ownership, or that the
underlying attach proofs have the required provenance. Those are concrete
refinement obligations. No wrap is possible for epochs in the modeled range.

## Verification

29 new statements: 21 delivery/assembly, 8 epoch-ledger. The runner checks
the complete saved data-plane evidence (model hash and prover summaries)
and the saved record/bitmap proofs against current files, then recompiles
those two Lean modules and the new module. The Tamarin statements are not
imported as Lean proof objects; their trace correspondence is explicit in
the conditional theorem. Source hashes, previous evidence hashes, prover
reports, exit status, and Lean version are preserved in a new log directory.
The same 4 GiB/no swap/200% CPU guarded scope is used sequentially.

`python3 run-delivery-composition.py`

A successful run proves the stated composition in the labelled receiver and
epoch models, with explicit cryptographic and ownership contracts. It is not
a full proof of MBox, a Go refinement, or a computational reduction.
