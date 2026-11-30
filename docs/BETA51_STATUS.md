# beta.5.1 — development checkpoint

## Scope and compatibility

This is a stability release, not a wire-protocol revision. Preserve beta.5
clients, origins, gateways, relay configurations and subscriptions. Require
both upgrade directions to be tested before release. APTCP is beta.6 only.
Avoid UI redesign and speculative abstractions. Do not deploy to production
without the maintainer's explicit decision.

## Baseline and verified work

- Baseline: `7e9efd267852ca6d617c8da208372cceb6b1955f` (`develop/beta.5`).
- 01a: `329e7f8` — retry QUIC after failed HTTPS, preserve retry backoff;
  maintainer reported 9 targeted pytest tests passed.
- 01b: `be23013` — keep recovering after five temporary failures;
  maintainer reported 430 pytest tests passed.
- 01c: adaptive failback with jitter and cap; maintainer reported 430 pytest
  tests passed. Commit SHA not yet provided at this checkpoint.
- 02: proposed client-only lifecycle/diagnostic/passive HTTPS patch.
  Standalone Go lifecycle race tests and Java reason parser were run by the
  patch author. Full-checkout validation, APK build and field testing pending.

## Evidence and decisions

The event logs from 29–30 Nov contain two terminal recovery stops, both
followed by a quick manual QUIC start. Two likely automatic failbacks were
observed. These are symptoms, not proof of the underlying network cause.
The old Go main returned success after an internal fatal tunnel failure;
this explains why exit code 0 was insufficient to diagnose the failure.
The patch preserves fail-closed behavior and adds fixed local reason codes.
A passive health probe must keep DOWN eligible while a response is pending;
new traffic must wake passive health monitoring. Retry HTTP 408/429 using the
existing bounded DOWN policy. Do not retry expired 404/410 sessions forever.
No wire format, authentication, queue/replay, server or relay changes in 02.

## Next

1. Apply 02 to the local branch and run full pytest and Go tests (including race).
2. Investigate remaining shutdown causes, FastCGI errors, Android lifecycle,
   authenticated failback and actual HTTPS/QUIC behavior; change server only
   when a concrete defect requires it. No production changes during coding.
3. Prepare the minimal session/transport boundary for APTCP and finish
   milestone #28–43. Keep old protocol compatibility.
4. Build and verify beta.5.1 against beta.5 origin/relay; if server changes are
   needed, also test beta.5 client against beta.5.1 server. Verify upgrade,
   rollback, Doze, fail-closed, energy and real network behavior. Do not mark
   unperformed field tests as passed.

Use this file and the actual Git history when continuing in a new chat.
Update the checkpoint after each accepted block, not after every small edit.
