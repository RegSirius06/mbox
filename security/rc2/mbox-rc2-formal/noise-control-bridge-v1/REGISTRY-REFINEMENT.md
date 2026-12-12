# RC2: registry safety within one root lifetime

This research supplement adds no production code and replaces no verified
model. It addresses the registry/ownership portion of RESUME-CHAIN.md's
remaining obligations. It is not a second cryptographic handshake model.

## Source projection (manual review)

Frozen source: `d560aff996567faafc68569a97faaae097cbe711`.
The following were inspected through the repository at that exact revision:

| Source | Blob | Registry effect |
|---|---|---|
| `server/session.go` | `91401ca99ed21b8d1d9fb76a66f94a369011a754` | `registerSession` lines 115–124, 172–181: no live SID overwrite, no counter wrap; resume requires live bound root. Allocation increments `nextGeneration`; fresh initial carrier becomes active immediately. `closeSession` lines 244–256: remove and detach under `sessionsMu`. |
| `server/mbd3_registry.go` | `acc5158b846c0fbda4d23e8812453c2e62dd2420` | `markMBD3Bound`: sets bound on live registered root. `findMBD3Resume`: authorization and identity/lifetime checks. `activateMBD3Carrier` lines 67–86: checks root, registered object and generation, deletes displaced active carrier, sets watermark; equal generation is allowed. `noteMBD3DetachLocked`: clears activeID only, not activeGeneration. |
| `server/mbd3.go` | `0a52da5e79f251055ffc4eb8e5f953c033a1d688` | `stop`: marks closed and removes all carriers belonging to root under registry lock. |
| `server/http_handlers.go` | `ea0f04b8e0c26bb283adabc24feb7651e52e73a3` | `handleDown` checks MAC and refreshes the session but does not call activation. Failures may remove/close state. `handleUp` authenticates record before parsing frames. |
| `server/streams.go` | `7a060ec0154281c4dc03ddd7914ed54b0340f1d9` | `handleFrame`: nonzero streamID and empty OPEN payload, then activation under activateMu, before stream admission. |

Map one fixed logical root object lifetime to State:
- `allocated` = nextGeneration; `watermark` = activeGeneration.
- `live g` = a registered carrier object of generation g for that root.
  Generations represent object lifetimes, not merely textual SIDs.
- `Current s g` = root not closed, g live, g equals the watermark. For
  the mapping, the concrete activeID must name that object, or be empty
  exactly when the last active object is no longer live.
- `initial` represents successful fresh-root registration (generation 1,
  unbound, active). A resume registration requires the bound flag.
- `activate` removes the previous active generation, keeps the remaining
  live candidates, and selects the supplied live generation. Equal-generation
  successful activation preserves live membership.
- `remove` is a committed registry deletion; `stop` a committed root closure.
  Failed operations without registry mutation and successful DOWN refreshes
  stutter. Other effects such as ACK, lastSeen, queue updates, stream dial
  failure, or shutdown are not modeled as effects of a DOWN stutter.

This is a permissive projection: global admission, carrier-count limit,
policy/expiry, crypto verification, and failure paths can further restrict
transitions. No proof of their guards is derived here. The abstract state
represents serialized registry commits under sessionsMu; real lock coverage,
object allocation/aliasing and all callers must be reviewed before claiming
Go trace inclusion. The per-root reasoning requires that generation allocation
never reuses a generation within a lifetime (the code rejects uint64 wrap),
and that a fresh session object is registered once. Across root lifetimes a
random textual SID collision is not ruled out by the mathematical model.

## New obligations

`RC2Registry.lean` proves (pending the actual Lean run):
- registry consistency and watermark monotonicity on arbitrary finite paths;
- uniqueness of the current registered object, without assuming only one live
  candidate;
- no resurrection of an allocated generation once it is removed;
- displaced or detached generations cannot be activated again;
- a strict first promotion cannot repeat; equal-generation successful calls
  can stutter in this registry projection;
- a closed root cannot accept a later promotion;
- witnesses: initial active-before-bind, two registrations, promotion of an
  older still-live candidate, eligibility of the newer one, and server-side
  DOWN eligibility after promotion.

The last witness distinguishes the previously proved *honest client standby
emission* invariant from *server receipt*: delayed/replayed signed DOWN can
arrive after promotion. No assertion of authenticated liveness from HTTP 204.

`check-registry.py` is an independent bounded state enumeration used only for
sanity checks. It is not the inductive proof and does not check the Go code.

## Acceptance and remaining gaps

The already successful `CONDITIONAL_EXACT_RESUME_CHAIN` is retained unchanged.
Do not treat the new registry proof as a proof of its assumptions. The Tamarin
chain records first authenticated promotion, not persistent current ownership;
a concrete observation-preserving mapping must relate that event to a strict
watermark increase in this registry. The exact key-output interface including
malicious/unmatched Noise sessions is still open. Full client recovery/health
and local/record boundary correspondence are also open. No computational
reduction, whole-program trace refinement, or unconditional VPN security claim.

Run from the existing noise-control-bridge-v1 directory:

    python3 check-registry.py
    bash run-registry.sh

The runner snapshots the Lean input and records the exit status, required
axiom reports, and limits. It does not rerun Tamarin or modify earlier results.
