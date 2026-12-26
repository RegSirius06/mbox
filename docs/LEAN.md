# What Lean checked

[Handbook](README.md) · [Proof catalogue](security/lean.md) · [Русский](ru/LEAN.md)

The [published record](../security/rc2/evidence/v3.3/claims.tsv) contains eleven claims about **all executions** of a fixed symbolic model and one claim about **a particular possible execution**. A trace is a finite sequence of allowed transitions. Each event carries its position in that sequence. We use ≺ for “occurs strictly earlier”.

## Theorem 1. Server registration follows authorization

**Hypothesis.** In an allowed trace the server registers a candidate to resume a session for a given client and logical root.

**Conclusion.** For that same client and root the trace contains

> initial candidate ≺ successful BIND ≺ authorization ≺ registration.

The corresponding RESUME handshake also precedes authorization.

**Proof.** The rule that registers the candidate needs an existing authorization fact. The only producer of that fact is the authorization rule. Its premises include a pending handshake and an established binding for the root. The binding comes from the server's BIND transition, whose own premises refer to the initial session. Every premise must already exist when consumed. Following the dependencies backwards gives the stated order. No ordering between the handshake and BIND beyond those dependencies is asserted. ∎

Formal claim — `joint_server_root_chain`. See the [proof catalogue](../security/rc2/THEOREMS.md) for notation and the remaining statements.

## Theorem 12. An honest RESUME is possible

**Statement.** There is an allowed trace with an initial handshake, both successful BINDs, a client RESUME proof, server authorization and registration, then client completion. The resumed session ID differs from the root, the carrier control key differs from the root key, and the trace has no PSK, static key or carrier control key disclosure.

**Proof by construction.** The [witness](../security/rc2/lean-joint-v3.3/Reach.lean) assigns fresh names and specifies 37 transitions. Each transition is checked against the preceding state, including consumed and persistent facts. The resulting events meet the ordering, inequality and non-disclosure requirements. One witness suffices for existence. Its length does not bound the universal claims. ∎

Formal claim — `joint_honest_resume_reachable`. The text here summarizes the argument. [Theory.lean](../security/rc2/lean-joint-v3.3/Theory.lean) collects the machine-checked result.

## Reproduce the result

Use the matching checkout and [environment requirements](../security/rc2/lean-joint-v3.3/README.md) including Lean 4.19.0 installed in advance, Linux with user systemd and cgroup support. Run as a regular user from the repository root.

```bash
cd security/rc2/lean-joint-v3.3
bash verify.sh
```

Require exit status zero and `MBOX_RC2_LEAN_SOURCE_12_OK`. Compare the model hash, 34 replayed modules, 77 axiom reports and twelve claims with the [recorded summary](../security/rc2/evidence/v3.3/summary.txt). Review the [verification script](../security/rc2/lean-joint-v3.3/verify.sh) first.

These are results about the pinned model. They do not establish correct code generation, implementation equivalence, leak freedom, server availability or safety of a particular deployment. [Scope and limitations](SECURITY.md)

## Verification after RC3

The portable Lean 4.19.0 replay succeeded for [revision b916b10](https://github.com/RegSirius06/mbox/commit/b916b109a5bafaaf6e20e87ae1b7979c77e53b53). All 24 tests passed. Regeneration reproduced 17 rules and 12 claims. Replay checked 34 modules and 77 axiom reports. The Go witness matched all 14 OPEN, BIND and RESUME events in order.

Recovery latency, path scheduling and access periods are outside this model and require separate tests. Portable replay does not issue the dedicated lab acceptance marker. To reproduce it from the project root, select the pinned Lean build in the [instructions](../security/rc3/README.md).

```bash
git rev-parse HEAD
(cd security/rc2 && sha256sum --quiet -c SHA256SUMS)
python3 security/rc3/replay.py "$(elan which lean)"
python3 security/rc3/check_trace.py
```
