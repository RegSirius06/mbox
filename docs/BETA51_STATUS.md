<!-- MBOX-BETA52-DOCS -->
> **Historical material, not 1.0.0-beta.5.2 deployment guidance.** Original text, version references, commands and test evidence are preserved. Any “current” statements below refer to the period described there. For 1.0.0-beta.5.2 use [status](BETA52_STATUS.md) and [documentation](README.md). The private APK still identifies as 1.0.0-beta.5.1.

# beta.5.1 — development checkpoint

## Scope and compatibility

This is a stability release, not a wire-protocol revision. Preserve beta.5
clients, origins, gateways, relay configurations and subscriptions. Require
both upgrade directions to be tested before release. APTCP is experimental in beta.5.2, outside beta.5.1.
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
- 03: `d4cacc8` — network callback, event-driven recovery and probe observation
  fixes; maintainer confirmed 436 pytest tests. Full archive baseline reproduced:
  436 pytest and client/server/relay/common race tests. Device verification pending.
- 04: bounded health queue wait, stopped-queue rejection,
  UDP congestion isolation, fresh DATAGRAM epochs on uncertain attach and an
  Origin stale-epoch installation guard; diagnostics and profile flags. The
  only server implementation change is the DATAGRAM guard; relay unchanged.
  Client and server wire formats are unchanged. Full checkout: 438 pytest
  passed; client/server/relay/common race and vet passed; source layout and
  release-doc gates passed. Go core Android ARM64 cross-build passed (Go 1.23.2
  in the reviewer environment). Mixed binaries from the reconstructed original
  beta.5 development base and 04 passed in both directions: local signed-origin
  HTTP frontend, real Noise + heartbeat, two TCP echo streams with 256 KiB
  round trip per direction. Not a real HTTPS/QUIC/REG.RU or Android field test.
  Maintainer confirmed 438 pytest, Go race (including native-quic), source
  layout and documentation gates, ARM64 binaries and assembleRelease.
  Signed APK installation and device verification remain pending.

- 05 (maintainer reported tests passed): threshold raised to 15 unsuccessful recovery cycles,
  automatic retries continue indefinitely for transient failures. Reset the
  counter immediately after authenticated verification, retain bounded backoff
  until stable connectivity. Show configured emoji in names, not inferred flags.

- 06: in-app release panel, stable/beta selection, explicit VPN-only APK download and Android installer handoff; versionName 1.0.0-beta.5.1 / versionCode 13. Maintainer reports the signed candidate installed and working with beta.5 Origin during a short field test. Long-duration and in-app installer acceptance remain open.
- 07: modal update dialog rather than a persistent home-screen row; stable + beta policy tests; current admin labels and documentation aligned. Actual dialog and installer behavior still require device verification.

- Field report 1 Dec 2026: signed `c366545` installed; new client worked with
  beta.5 Origin before upgrade, and maintainer reports beta.5 client worked
  with beta.5.1 Origin after upgrade. New diagnostics show two UDP flows and
  real Telegram call traffic; DATAGRAM subsequently retired on idle. Six
  DOWN HTTP 500 events occurred in a short HTTPS test without a core fatal
  event; YouTube worked. A network-loss/change sequence recovered QUIC in
  approximately 1.7s and 0.6s. These are short device tests, not full acceptance.
  Origin/admin/subscriptions updated; QUIC gateway and remote REG.RU relay
  retained. User database verified with two enabled accounts.
- 08: concurrent protected H3/HTTPS HEAD preflight on awake AUTO recovery,
  first reachable candidate gets the sole authenticated OPEN. Late QUIC
  reachability in the same 2.5s window can request normal failback once HTTPS
  verifies. A failed preflight falls back to existing selection; at most two
  candidate workers and one race per 120s per current network generation.
  Full parallel authenticated MBox OPEN is still unsafe on MBD2. Coalesce
  VPN notification updates, use authoritative CONNECTED text at dispatch,
  and color the selected-profile marker using the theme accent. Maintainer reported all tests, signed build and device smoke acceptance passed.

- Final field evidence: Maintainer smoke tests on 1 December 2026 confirmed beta.5 ↔ beta.5.1 client/Origin interoperability in both directions, in-place APK installation, real Telegram UDP/DATAGRAM, HTTPS YouTube, panel edits and subscription emoji without duplicate profiles. Patch 08 (`8114852`, 445 Python tests reported passing) recovered after a network change via HTTPS in about 0.90 s and returned to verified QUIC in another 0.36 s; the exported log covers only 48 seconds of that build. These are short maintainer tests, not a comprehensive transport/device matrix.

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

## Scope of the remaining acceptance

- #28, #41: FastCGI/HTTPS field A/B and correlation with client HTTP failure
  labels; no causal claim for REG.RU HTTP 500, no relay changes without evidence.
- #29, #30, #32, #35, #36, #37: physical power/leak/Lockdown/installer/rollback,
  network, sleep and notification tests remain. No success claim from mocks.
- #31: new in-app update UI; real download, certificate mismatch, permission and installation acceptance remain.
- #33, #34, #42: revised client lifecycle, recovery and diagnostics; real
  partial failures and failback still need verification. Parallel authenticated
  race remains open: same-device OPEN supersedes a live beta.5 session.
- #38: profile and subscription names display the owner-supplied emoji,
  including flags; undecorated names get a neutral symbol. No inference
  from egress IDs and no extra network requests.
- #39, #40: controlled site/Yandex comparisons with the same egress remain.
- #43: migration instructions drafted; final release references/publication
  remain pending. Existing beta.5 tag and APK must not be changed.

## Next

1. Finalize bilingual release documentation, verify CI and production APK signature, and publish the prerelease. Keep the prior APK and tag unchanged.
2. Verify release identity/versionCode and release notes before a public beta.5.1.
   Confirm existing signing identity and in-place update on a spare device.
3. Short bidirectional field compatibility reported; extend to sustained
   traffic and all relevant transports. No further server update for 08.
4. Exercise #28–43; keep unperformed field acceptance open. Capture event log
   and correlated Origin/relay logs if the observed failures recur.
5. Publish beta.5.1 as an MBD2 prerelease once the candidate passes the
   maintainer's release gate. Keep a maintained 5.x branch. Develop the
   independent MBD3/APTCP experiment in beta.5.2 (initially Lab only, MBD2
   remains the production default); beta.6 removes MBD2 only after a proven
   migration. See [the boundary](BETA51_APTCP_BOUNDARY.md) and
   [migration instructions](BETA51_MIGRATION.md). No APTCP or wire change in 5.1.

Use this file and the actual Git history when continuing in a new chat.
Update the checkpoint after each accepted block, not after every small edit.
