# RC2: exact conditional activation chain, v1

No production files are changed. This package adds four Tamarin lemmas and
one Lean consequence of the **same 14-rule transition system** that produced
11 VERIFIED results. It does not import unproved lemmas via `[reuse]` or
`[sources]`, change the protocol, or rerun DH. The old model SHA256 is
`e17346cda42d67773d6e93d5fc11ec88f5a427373e88f5485446f5354c3e991a`.
The runner checks that the rule prefix is byte-identical and requires the
five relevant existing VERIFIED universal results and both reachability
witnesses, with their logs and frozen input, before starting.

## Target theorem

If `ResumeActivated(c,root,ep,rk,sid,ck,uk,n)` occurs at position i,
and no root key, corresponding carrier control key or UP key was disclosed
before i, then the trace contains matching events in this order:

```
ServerBindAccepted(c,root,aptcpSID,rk)
  < ClientAPTBound(c,root,aptcpSID,rk)
  < ResumeIssued(c,root,ep,rk)
  < ResumeAuthorized(c,root,ep,rk)
  < ResumeCandidate(c,root,ep,rk,sid,ck,uk)
  < ResumeClientComplete(c,root,ep,sid,ck,uk)
  < FrameOpenIssued(c,root,sid,uk,n)
  < ResumeActivated(c,root,ep,rk,sid,ck,uk,n).
```

In addition, the same activation node has `HTTPAccepted` for POST/UP with
that SID and control key, and a prior exact matching `HTTPTagIssued` including
max, seq and ack. The theorem does not force any particular order between
issuing the HTTP tag and issuing the record. It is an existence/agreement
property, not a proof of exactly-once TCP delivery or progress. The earlier
first-promotion uniqueness proof remains separate.

The four new Tamarin lemmas establish missing correlations: the matching
Bind of the issuing root, the candidate behind completion, the equality of
candidate contexts/timestamps, and the HTTP acceptance at activation. They
are checked independently on exactly the old transition system, with no
extra trace restrictions. Lean `honest_activation_exact_chain` uses the
four results and five earlier universal formulas as explicit hypotheses
on one trace's event predicates, eliminating the three reveal alternatives
with transitivity of time order. Nat represents the ordered positions of a
finite trace. The formal Lean proof is a logical consequence of those
formulas, not a mechanically imported Tamarin certificate. The correspondence
between these Lean predicates and the Tamarin action facts is by inspection
of their signatures and the displayed formulas. The runner reports
DERIVED_LOGIC only after all required logs verify and Lean accepts the proof.

## Source correspondence checked

GitHub repo RegSirius06/mbox, RC1 final `dab512104647d4e430c8fd9a2d91027ca54ee845`
and frozen RC2 `d560aff996567faafc68569a97faaae097cbe711` were compared by
fetching each exact file. The following files have identical content/blob IDs:

| Path | Git blob in both revisions |
|---|---|
| common/noise/noise.go | 8ac60c3a708675a079972dbca23f4d7cad403517 |
| common/controlmeta/controlmeta.go | a7162862ece3736ccd47e90d7c6a1eb9fb93fa99 |
| common/mbd3/adapter.go | 51f3f33c14caacf71279b8dfd2b2fe608e676dc4 |
| client/crypto.go | 0baff88a6c080c1c2c008e946d5933bd78f4ec66 |
| server/crypto.go | 527a26a3ead724766dcb43f56f0f39c71e82bf88 |
| common/wire/noise_record.go | 6e1627fb8ca015453d413212eeea972997bafbfb |
| security/formal/mbox_verified.spthy | f48977cd30535c0e56dfa137e9dc6897bf911e22 |

This supports reuse of the *unchanged symbolic theory* and the previous
manual key-schedule correspondence; it is not a trace inclusion theorem
for newly added callers or observations. See the RC1 REFINEMENT_FINAL_RC1.md
for its explicitly manual, conditional projection. RC1's verified
`matching_resume_session_secrecy` is about matching sessions in its own
model, not all attacker-created candidates. This package does not assume
that all unmatched Noise sessions have secret keys.

## Remaining integration obligations (not another list of proven claims)

1. Key interface: show concrete initial and resumed Noise executions,
   including unmatched, malicious and compromised sessions, project to the
   assumed ideal key-output interface or to the explicitly stated failure/
   compromise cases. Key secrecy of a matching honest session alone is not
   this composition theorem. Keep early OPEN's lack of forward secrecy.
2. Registry/standby/recovery: show the actual concurrent server transitions
   preserve the generation and ownership invariants; distinguish client
   standby DOWN emission from delivery of delayed/replayed signed HTTP,
   first authenticated promotion from successful stream admission, and
   logical health from unauthenticated HTTP 204. The previously verified
   Lean generation/standby models are local abstractions. A first-promotion
   event is not a proof that a carrier is presently active or the only live
   candidate. The initial carrier can be active before logical Bind.
3. Record and endpoint boundary: preserve previous nonce, replay, local
   IPC, provisioning and trusted origin assumptions under RC2; test the
   pinned implementation on the lab. No full Go trace refinement, liveness,
   traffic-analysis guarantee or computational reduction is claimed.

Do not sum counts of lemmas across theories as a security percentage. The
new final theorem closes the *conditional symbolic activation agreement*
obligation only. It is not a proof of all the above integration obligations.

## Run (from noise-control-bridge-v1)

```
python3 run-resume-chain.py --check
python3 run-resume-chain.py
```

Sequential. 4 GiB, no swap, CPUQuota 200%, two RTS capabilities. The runner
stops on the first failure. Old logs and models are not modified. Results
are recorded per job under `~/mbox-rc2-formal/results/logs/rc2-resume-chain-v1`.
