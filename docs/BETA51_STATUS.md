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
- 01c: `1919212` — adaptive failback with jitter and cap; 430 pytest passed.
- 02: `778e8f7` — client lifecycle, diagnostics and passive HTTPS. Maintainer
  confirmed 432 pytest tests, Go client/server/common race tests, ARM64 core
  and native QUIC builds, and Android assembleRelease. Field testing pending.
- 03: proposed network callback, event-driven recovery and probe observation
  fixes; host regression for missed handover passed. Full checkout and device
  verification pending. No server or wire changes.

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

1. Apply 03 to the local branch; run full pytest and build checks.
2. Investigate remaining shutdown causes, FastCGI errors, Android lifecycle,
   authenticated failback and actual HTTPS/QUIC behavior. Both the old and new
   FastCGI relays exhibited HTTP 500 in field logs; source inspection alone
   does not establish the cause. Collect correlated client and relay/Origin
   evidence on the next authorized field run. Change server only when a
   concrete defect requires it. No production changes during coding.
3. Prepare the minimal session/transport boundary for APTCP and finish
   milestone #28–43. Keep old protocol compatibility.
4. Build and verify beta.5.1 against beta.5 origin/relay; if server changes are
   needed, also test beta.5 client against beta.5.1 server. Verify upgrade,
   rollback, Doze, fail-closed, energy and real network behavior. Do not mark
   unperformed field tests as passed.

Use this file and the actual Git history when continuing in a new chat.
Update the checkpoint after each accepted block, not after every small edit.
