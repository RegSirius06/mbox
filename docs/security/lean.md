# From client binding to RESUME registration

[Overview](../LEAN.md) · [Русский](../ru/security/lean.md)

Which events must have occurred when the server registers a candidate for session resumption? First we prove a property of the client. We then combine it with other checked statements to establish an ordering across both endpoints.

## 1. Definitions

**Definition 1.** A trace is a finite execution of the [17 model rules](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy) under the formalized semantics, starting from the empty initial state. Write `A(x) @ i` if transition *i* emits event *A* with arguments *x*. Indices denote transition order, independently of wall-clock time. A transition may emit several events.

**Definition 2.** Let *c*, *r* and *k* denote a client, its logical session root and the root control key. Write *a* for the APTCP binding identifier and *x* for the RESUME attempt parameter. Matching requires equality of every shared argument specified by the formula.

**Precedence lemma.** If a transition requires an internal state fact absent from the initial state, an earlier rule produced that fact with the same arguments.

*Proof.* Initially no internal fact is available. After each step, an available fact either persisted from the previous state or was added by that step. Follow the finite prefix backwards to the first appearance of the fact. This gives the required preceding transition. Reusing a persistent fact does not change when it first appeared. This argument concerns internal state facts which cannot be supplied as arbitrary network messages. ∎

## 2. Client root chain

**Theorem 2, `joint_client_root_chain`.** In any admitted trace, `ResumeProofIssued(c,r,x,k) @ i` implies that there exist *a, h, u, d* and indices *n < b < i* such that both of the following hold.

- `ClientNoiseComplete(c,r,h,k,u,d) @ n`
- `ClientAPTBound(c,r,a,k) @ b`

Here *h* is the transcript hash and *u, d* are the two directional keys of the initial session.

*Proof.* Fix an arbitrary occurrence of the event in the hypothesis. The emitting rule `ClientResumeOpen` requires a `ClientRootBound` fact. By the lemma it was produced earlier. Its sole producer, `ClientBindAccept`, emits `ClientAPTBound` in that same step. Denote the index by *b*.

Next trace the `ClientBindSent` premise of `ClientBindAccept`. It originates at a `ClientBindProof` step *j < b*. That step requires `ClientRootPending`, produced by `ClientComplete` together with `ClientNoiseComplete`. Call this index *n*. The internal facts carry the same *c, r, k* through the transitions. Hence *n < j < b < i*. Dropping the intermediate index *j* yields the claim. ∎

Lean establishes the binding history in [prior_client](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/Structure.lean#L149-L170) and handles the last step in [joint_client_root_chain](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/Structure.lean#L213-L228).

## 3. Registration without prior disclosure

**Definition 3.** Call a registration at *i* clean if, before *i*, the model records no PSK disclosure for *c*, no disclosure of a static key corresponding to a profile for *c*, and no control-key disclosure for the exact triple *(c,r,k)*. The time constraint applies to the disclosure. The source formula places no ordering constraint on the profile event itself relative to *i*.

**Theorem 11, `joint_clean_resume_registration_chain`.** Suppose `ResumeCandidate(c,r,s,x,y,h₂,k,k₂,u₂,d₂) @ i` is clean. Then there exist *a, h, u, d* and the following events in the same trace.

| Index | Event |
|---|---|
| p | `ServerCandidate(c,r,h,k,u,d)` |
| q | `ClientNoiseComplete(c,r,h,k,u,d)` |
| b | `ServerBindAccepted(c,r,a,k)` |
| t | `ClientAPTBound(c,r,a,k)` |
| e | `ResumeProofIssued(c,r,x,k)` |
| z | `ResumeAuthorized(c,r,x,k)` |

Both **p < q < t < e < z < i** and **p < b < t** hold.

*Proof.* By the server root chain (1), an authorization at *z* precedes registration. By authorization origin (6), before *z* either the client issued a proof or one of the listed disclosures occurred. A disclosure would violate cleanliness since *z < i*. Thus *e < z*.

Apply Theorem 2 at *e*. There is a client binding at *t < e*. BIND origin (7) and cleanliness imply that the server accepted the same binding *a* at *b < t*. By claim 5 the matching bindings yield initial events with common *h, k, u, d* and indices *p < b* and *q < t*.

It remains to show *p < q*. At *p* the initial registration rule also emits `JointRegistered(c,r,r,h,k,u,d)`. At *q* the client emits `JointCompleted` with the same tuple. By claim 8 and cleanliness, a registration of that tuple occurs at some *p′ < q*. Registration uniqueness (3) gives *p′ = p*. Hence *p < q*, establishing all the stated inequalities. ∎

The theorem leaves *q* and *b* unordered. Subsequent activation of the candidate lies outside the claim. The [Lean composition](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/Results.lean#L80-L87) uses eight premises for the same trace, including the paired emission of initial events.

## 4. Results index

The [published report](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/evidence/v3.3/claims.tsv) records `LEAN_SOURCE_PASS` for every row. Rows 1–11 concern every finite admitted trace. Row 12 supplies a witness for one possible trace.

| No. | Formula | Scope |
|---|---|---|
| 1 | [`joint_server_root_chain`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L264) | Server root chain |
| 2 | [`joint_client_root_chain`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L275) | Client root chain |
| 3 | [`joint_registered_output_scope`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L282) | Registration uniqueness for a matching key of the same kind |
| 4 | [`joint_registered_key_families_disjoint`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L291) | Separation of key families |
| 5 | [`joint_matching_bind_has_matching_noise`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L301) | Matching BINDs imply a matching initial handshake |
| 6 | [`joint_resume_authorization_origin`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L329) | RESUME authorization origin subject to disclosure alternatives |
| 7 | [`joint_bind_origin`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L338) | BIND origin in both directions subject to disclosure alternatives |
| 8 | [`joint_completed_origin_or_credentials`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L351) | Prior registration or credential disclosure |
| 9 | [`joint_matched_control_knowledge_requires_reveal`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L363) | Knowledge of the matched control key requires its disclosure |
| 10 | [`joint_matched_directional_secrecy`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L370) | Directional secrecy for matching events |
| 11 | [`joint_clean_resume_registration_chain`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L379) | Clean RESUME registration chain |
| 12 | [`joint_honest_resume_reachable`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L312) | Reachability of an honest RESUME |

## 5. Replaying the proofs

The [final theorem](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/Theory.lean) `MBoxPSK.Source.verified_theory` links the 12 formulas to the parsed source text. The [certificate](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/Certificate.lean) combines the universal properties with the reachability witness. The [run summary](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/evidence/v3.3/summary.txt) records 34 modules. The [77 dependency reports](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/evidence/v3.3/axioms.tsv) list only `propext`, `Quot.sound` and `Classical.choice`.

Start in a clean project checkout at the repository root. Use Linux with a working systemd user session and cgroup controllers, Bash, Python 3, GNU coreutils and an existing Lean 4.19.0 installation. Run as an unprivileged user.

```bash
(
  set -eu
  cd security/rc2/lean-joint-v3.3
  lean --version
  printf '%s  %s\n' \
    'a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429' \
    'lean-joint-v3.2/inputs/original.spthy' | sha256sum -c -
  bash verify.sh
)
```

Check for exit code zero and the final marker `MBOX_RC2_LEAN_SOURCE_12_OK`. Compare `claims.tsv`, `summary.txt` and `axioms.tsv` from the directory printed after `EVIDENCE:` with the published records. If they differ, do not transfer the earlier result to the changed model. The [verification driver](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/verify.py) checks the model digest, regenerates formulas and replays declarations through the Lean kernel.

**Scope.** The proofs use the symbolic semantics of the pinned model. Extending the conclusions to Go and Android would require a separate refinement proof. Quotas, web administration, subscription mirrors and operational availability lie outside this model and require their own checks.
