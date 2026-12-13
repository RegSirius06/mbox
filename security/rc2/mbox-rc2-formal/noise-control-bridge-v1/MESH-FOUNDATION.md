# MBox RC2 — general mathematical foundation, v1

Implementation anchor: `38c26743f70ad8b8c118eff1be0603c987f2349e`.
The prior proof anchor `d560aff996567faafc68569a97faaae097cbe711` has the
same client/, server/, common/, relay/, native-quic/, third_party/, security/
and deploy/ Git trees and go.mod/go.sum. Android service/UI changes are
NOT claimed equivalent by this package. This adds research-only files.

## 75 new Lean statements (theorems, supporting lemmas, and witnesses)

* `RC2Trace.lean` (10): finite labelled traces, concatenation, stuttering
  projection, forward simulation, sequential composition of simulations,
  transfer of state/trace properties, event visibility and order, transfer
  of forbidden observable events. The actual simulation must be proved
  for the systems being composed; the generic theorem does not prove it.
* `RC2RecordInvariants.lean` (35): allocation of disjoint nonce intervals,
  no nonce reuse or duplicate allocations, reliable/UDP key budgets,
  wire numbering (reliable starts at 0, UDP at 1), separation by logical
  edge lifetime/physical carrier/direction/lane/UDP epoch (conditional on
  key-scope injectivity), strict ordered outer-record acceptance, contiguous
  delivered prefix, at-most-once admission, UDP 64-position replay window,
  failed verification consumes budget but never moves replay window,
  persistent exclusion of every previously accepted counter (even after
  eviction), allowed out-of-order datagrams, cap exhaustion and witnesses.
* `RC2Mesh.lean` (30): arbitrary directed multigraph and path concatenation,
  edge policy, rejection of a path containing a forbidden edge, RC2 as one
  edge, projection of interleaved registries and their invariants, reuse of
  the actually imported RC2 activation theorem for each edge, and future
  route provenance with exact packet/route/payload identity and time order.
  The full provenance chain is derived by induction along the route, under
  link-origin and forwarding contracts and no relevant prior compromise.
  Includes an honest two-hop witness and a countermodel showing that
  authentic links alone do not prove source injection. The plaintext
  boundary theorem distinguishes hop-by-hop protection from endpoint-only
  confidentiality.

The proofs range over arbitrarily long finite traces or paths and arbitrary
node/edge types. Graphs may be cyclic; routing convergence, loop prevention,
route discovery, policy freshness and distributed consistency are not yet
modeled. An edge denotes a logical-root lifetime, not a physical carrier or
Android gateway generation; parallel edges are possible. A newly created
root must have a new edge/lifetime identity. `Registry.start` models already
allocated root instances, not arbitrary future membership of a real network.
Route tokens and packet identities are abstract future interfaces. No current
RC2 packet format is changed or asserted to contain mesh routing headers.

## Source correspondence (manual; not a Go refinement)

- `common/wire/noise_record.go` blob `6e1627fb8ca015453d413212eeea972997bafbfb`:
  SealNoiseRecord allocates a contiguous chunk interval after preflight;
  OpenNoiseRecord checks the full nonce interval and authenticates chunks.
- `common/noise/noise.go` blob `8ac60c3a708675a079972dbca23f4d7cad403517`:
  2^20 transport invocations per direction and 2*2^20 verification attempts.
- `client/crypto.go` `0baff88a6c080c1c2c008e946d5933bd78f4ec66` and
  `server/crypto.go` `527a26a3ead724766dcb43f56f0f39c71e82bf88`:
  mutex-protected counters, no continuing rollback of a used nonce. The
  reliable Run assumes correct preflight, all chunk seals succeeding after
  allocation, or failure with no seal; exact error/panic paths and ownership
  still need proof. Retries reuse bytes, not a new seal.
- `client/downlink.go` `b216d83bb601f515197d55dedf19c866897a2d3a`:
  single consumer, order by nextDown, pending records, discard of duplicates;
  only successful continuing ordered delivery is abstracted. `server/crypto.go`
  openUp requires the next counter. No exactly-once TCP/application theorem.
- `common/dgram/record.go` `3da23b596fd95542826253a2e8a5d88b98ca0ca0`:
  64-bit replay bitmap, high counter, authenticate before update, 2^24 message
  and 2*2^24 verification caps. The set model expresses the intended window
  semantics; a complete Lean bitvector-to-set simulation is still open.
  Independent finite checks compare bitmap/set behavior including shifts of
  63, 64 and 65 and the bounds. They are NOT universal machine proofs.
- `server/session.go` and `server/mbd3_registry.go`: exact existing local
  registry model imported without changes; the new graph interleaving is an
  extension of that abstraction, not a new concurrent Go proof.

## Precise acceptance scope

The runner checks the previous RC2Composition evidence, exact hashes of the
three old Lean sources, recompiles those sources, then compiles the new ones.
Tamarin logs are provenance evidence, not proof objects interpreted by Lean.
There are no new `axiom` declarations or `sorry`/`admit` proof holes. The
kernel must accept every new theorem and report only allowed standard axioms.
Theorems may have explicit hypotheses (Simulation, Projection, Contract,
separation of ideal key scopes, per-scope Run) which are NOT established for
all executable traces by this package. In particular, a valid proof of an
implication does not establish its antecedent. `VERIFIED_ABSTRACT` is the
correct scope; do not relabel it full RC2 security or mesh verification.

## Fixed remaining work, not unbounded theorem counting

1. Noise-to-post-handshake interface: prove concrete symbolic trace inclusion
   with matching identities/keys, compromise timing, and attacker-knowledge
   preservation for initial and resumed sessions including unmatched malicious
   candidates and probes. The old 8/8 Noise proof is initial-session scoped;
   previous RC1 matching-resume secrecy is proved in a different theory.
   Fresh ideal key names and private offer facts do not follow from a key
   secrecy formula alone. No such transfer is established here. `RC2Trace`
   provides the generic mathematical rule to use once a simulation is proved.
2. Record data plane: prove symbolic payload confidentiality and integrity
   for composed initial/resumed carriers, exact encodings/AAD, counter
   ownership, complete receive behavior, UDP bitset and epoch refinement;
   then concrete Go trace projection including failure/concurrency paths.
3. Current Android/Origin/relay trust boundaries: actual provisioning,
   local IPC, build artifacts, trusted egress, Android supervisor and VPN
   fail-closed behavior. This package does not prove OS or library internals.
4. Mesh specification before claiming mesh security: authenticated node
   membership, topology authorization, discovery/route selection, route
   versions and anti-replay, multi-root isolation, revocation, rerouting and
   optional end-to-end envelope. Prove per-hop data forwarding and knowledge
   contracts for the chosen protocol, not merely that the graph exists.
5. Computational reduction for X25519/HKDF/HMAC/AES-GCM, with concrete
   per-key and multi-session budgets, collision and compromise assumptions.
   No confidentiality against a plaintext-handling compromised endpoint,
   traffic-analysis resistance, arbitrary-network liveness or guarantees of
   anonymity follow from these mathematical safety properties.

## Run (Ubuntu security lab only)

Apply the patch inside `~/mbox-rc2-formal/noise-control-bridge-v1`, then:

    python3 run-mesh-foundation.py --check
    python3 run-mesh-foundation.py

All jobs sequential, 4 GiB cap, swap disabled, CPUQuota=200%, 180 seconds per
module. No Tamarin runs, no production changes and no GitHub pushes. Each
result is flushed to a fresh status.tsv under `results/logs/rc2-mesh-foundation-v1`.
