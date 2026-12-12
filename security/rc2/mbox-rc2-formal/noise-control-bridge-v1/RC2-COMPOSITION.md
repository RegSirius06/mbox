# MBox RC2 — scoped composition v1

Target revision: d560aff996567faafc68569a97faaae097cbe711.
This supplement only adds research files. No protocol, executable source,
existing model or old evidence is changed.

## What the proof actually composes

`RC2Composition.lean` imports the exact previously checked `RC2Registry`
(29 axiom reports) and `RC2ResumeChain` (exact activation chain) modules.
It does not replace them with propositions defined as True or with axioms.
The runner checks frozen SHA256 inputs, the 11 original Tamarin results,
the four extra Tamarin results, the old Lean composition and registry logs,
then builds the two imported Lean modules and the new module. No Tamarin
search is repeated. Prior logs are provenance evidence, not certificates
mechanically understood by the Lean kernel.

The new local recovery model is per successful/failed supervisor attempt.
Its reverse history contains a ready candidate, worker/bridge installation,
observed Established, a logical probe, exact matching logical PONG, the
post-probe deadline checks and publication. HTTP 204 and ignored events can
stutter; abort terminates the attempt. The proof uses an ordered subsequence
in histories of unbounded finite length. It concerns a prefix ending at
publication, not perpetual health or all subsequent failure behavior.

`promotion_safety` uses the nine event-formula premises of the prior chain,
with the root/control/UP no-reveal conditions, on a single projected trace.
It imports the registry invariants to show that a strict promotion makes
its generation current immediately, the former active generation is absent
and ineligible at every later projected state, and the same generation can
never again be a strict promotion. These are stronger than mere existence
of a past activation. State at i is before event i; i+1 is after the event.

`matched_recovery_safety` combines this result with the ordered local
recovery history **when both observed events are mapped to the same
physical SID and a prior server promotion is given**. This is intentionally
NOT a theorem that every client publication implies a matching server
promotion or that the carrier is still current at publication.

## Source correspondence (manual, not full trace inclusion)

Reviewed exact files:
- `client/mbd3_recovery.go` dd26496bb1b931f63d175211a4bca35dab79c180:
  `recoverMBD3` selects prepared or fresh `next`, calls `startCarrierWorkers`
  and `installMBD3Carrier`, observes `StateEstablished`, invokes
  `inner.healthProbeCarrier(budget,next.done)`, checks the attempt and window,
  calls `setMBD3UDPCarrier(next)` and returns. `reconnectMBD3` clears UDP and
  bridge ownership and retires the old carrier before recovery. `superviseMBD3`
  retains the original root SID/key and owns selection. A fresh factory can
  already start workers before it returns; the modeled install records the
  call sequence, not that this is the first worker start.
- `client/health.go` d2b1342425573da111c2c167b5b2341d0288b504:
  16-byte nonce from rand.Read, pending reply channel, stream zero and exact
  constant-time comparison. The logical PONG is not tagged with a physical
  SID. A successful select can race with failure/cancellation; publication
  is not an atomic guarantee of peer liveness. Nonce freshness is a
  probabilistic concrete assumption. The model records the accepted nonce;
  it does not prove entropy or absence of reuse across attempts.
- `client/mbd3_standby.go` 641a787895085b8132845af478b7f08add9470c6:
  prepared standby has no workers; empty DOWN and HTTP 204 do not authenticate
  remote health. An old signed DOWN may arrive after server promotion. Keep
  the earlier V4 result scoped to honest client standby emission.
- `client/session.go` df2cdf1e9cbd37ab7a52747af054bec0621da935:
  prepared handshake, idempotent worker startup; worker failure may occur
  asynchronously. `common/aptcpbridge/bridge.go`
  ad16003d7ac7f6e407f0dcdf986ecb323b8a37b9: SetCarrier cancels the old context
  and installs a dial callback; bridge work runs asynchronously. It is not
  evidence of completed physical attachment. APTCP logical data may already
  flow before the health check; only UDP publication is covered here.
- `server/session.go` and `server/mbd3_registry.go`: see the already verified
  registry model's source ledger. Initial registration may be active before
  Bind. Subsequent strict promotion is before physical stream admission.

## Exact boundary of the final result

The Lean `Projection` parameter is a contract, not an automatically
constructed projection of all executable traces. The final theorem is a
conditional consequence for traces satisfying it. In particular:
1. The nine symbolic event formulas must hold on the same trace; the ideal
   Noise key-output interface remains assumed. The verified initial and
   matching-session Noise secrecy statements cannot be used to claim that
   attacker-generated/unmatched sessions have secret keys. Modeling every
   possible concrete Noise session, with key exposure and application
   observations, and proving trace inclusion remains open. RC1/RC2 identical
   crypto source is evidence for reuse, not that missing proof.
2. Registry state and observed first promotions must correspond as stated
   by Projection. The prior registry proof checks all abstract serialized
   paths, not all concurrent Go paths, object aliases or allocation failures.
3. The client attempt projection assumes the actual local event boundaries.
   Logical PONG authenticity relies on the existing authenticated data path
   and trusted APTCP/OS endpoints. The physical provenance of the PONG is
   not proved. Client publication is not proof of persistent server ownership.
4. Encoding, record nonce/replay, credential delivery, endpoint isolation
   and egress trust remain separate scoped results/assumptions. No claim of
   full executable refinement, availability, traffic analysis resistance,
   cryptographic computational reduction or mesh security is made.

If this package verifies, the **scoped conditional mathematical composition**
is complete for the listed properties. Do not equate that with the still-open
full executable security theorem. These open obligations must be retained
in any final report; they should not be hidden by adding more local lemmas.

## Run

From the existing noise-control-bridge-v1 directory:

    python3 run-rc2-composition.py --check
    python3 run-rc2-composition.py

All three Lean jobs are sequential, 4 GiB memory cap, no swap, CPUQuota 200%,
180 seconds per module. Reports are written incrementally to a fresh directory
under ~/mbox-rc2-formal/results/logs/rc2-composition-v1. Only a successful
compiler exit, exact expected axiom reports and verified resource guard can
produce DERIVED_LOGIC. The prior two modules are compiled to .olean for import;
this is not a new Tamarin proof search.
