# MBox 1.0.0-rc.2 — implementation and acceptance record

**Source baseline:** `ebbb5a9e6e657f11d6271e8b4d1001dcccb7590c` (merge of PR #68).
**Release state:** release candidate; not a stable release.

[Русский](ru/RC2_ACCEPTANCE.md) · [Overall status](STATUS.md) · [Origin installation evidence](RC2_ORIGIN_INSTALL_ACCEPTANCE.md) · [Physical Android audit](RC2_PHYSICAL_LEAK_AUDIT.md)

This page replaces the earlier RC2 design/acceptance proposal. It records the implemented RC2 behaviour and the evidence actually available; an item is not marked PASS merely because code or a unit test exists.

## 1. Implemented RC2 behaviour

### Unified reconnect and warm standby

- Manual reconnect, automatic recovery and planned carrier promotion use one reconnect/activation owner.
- MBD3 keeps the logical APTCP session separate from its physical QUIC/HTTPS carrier.
- The client can race eligible protected QUIC/HTTPS candidates during recovery. Only a selected authenticated candidate is promoted; competing candidates do not independently resume the same logical session.
- In Active policy, one dormant authenticated carrier may be prepared on the alternate path. It is not attached to APTCP and does not carry application data. It is single-use, generation-checked and limited to three minutes of age.
- Standby refresh uses a signed empty DOWN request. A successful empty DOWN is not treated as proof of logical liveness; normal authenticated RESUME and a logical liveness check are still required before the carrier is considered resumed.
- Recovery is bounded by five windows and a 28 minute 40 second overall budget. Three consecutive authenticated RESUME rejections trigger the local decision to abandon the old logical session and attempt a fresh MBD3 session. A fresh session cannot preserve the old TCP streams.
- This is not multipath and does not guarantee uninterrupted traffic, zero downtime or a successful recovery when the network, Origin or egress is unavailable.

### Android UX and operation

RC2 includes the Android profile/subscription and stability UX work: profile grouping and selection, subscription actions, localized guidance, notification settings, a stability recommendation after repeated unexpected losses, and quick-settings entry points. The active/passive policy controls background liveness maintenance; neither mode overrides Android's scheduling, Doze, Lockdown or OEM behaviour.

The Android service retains the TUN/HEV path while performing supported recovery operations. A `CONNECTED` state means the authenticated MBox path passed its current verification; it is not proof that every application, destination or egress is reachable.

### Origin and installer

The RC2 installer work adds dependency bootstrap for the exercised Ubuntu/Debian fresh-install path, retains explicit fresh-install versus upgrade operations, creates pre-upgrade backups and provides an explicit software-restore operation. The installation evidence is limited to the disposable Ubuntu 24.04 lab described in [the installation report](RC2_ORIGIN_INSTALL_ACCEPTANCE.md).

### Web administration

The RC2 repository contains a browser-based Origin administration panel and subscription/relay services. This is an administrative Control Center, not a browser-based end-user VPN client. Keep it private by default. Component-specific UI labels are not a substitute for the product release identity or a compatibility check.

## 2. Verification and recorded evidence

| Area | Recorded result | Scope |
|---|---|---|
| GitHub Actions for the merged research PR | 14 successful checks; 2 `long-transport` jobs skipped | Go, race, fuzz smoke, native QUIC, Python, Android and secret scan passed. Skipped long-transport jobs are not a pass. |
| Lean v3.3 | 12 claims `LEAN_SOURCE_PASS` | 11 universal claims and one existential honest-RESUME witness in the pinned symbolic source semantics. |
| Lean package | 34 modules replayed; 77 axiom reports; 24 regression tests passed | Lean 4.19.0; see `security/rc2/evidence/v3.3/`. |
| Origin installation | Exercised scenarios passed | Disposable Ubuntu 24.04 VM; see the report for the exact tested source and local patch context. |
| Physical Android leak audit | Mixed result; not a blanket PASS | Some QUIC/failover scenarios had no direct user internet traffic observed; direct DNS/TCP was observed in other scenarios. See the full audit. |

The exact RC2 source archive at `ebbb5a9` passed all 491 tests under `tests/` in the local verification run for this documentation pass; the merged-PR Python CI job also passed. The research branch alone had a smaller collection because it did not include twelve later RC2 UI tests.

## 3. Remaining release gates

- **Release artifacts:** this acceptance record does not itself certify a signed distribution set. Before publication, build the client/server artifacts from the exact RC2 release source and verify their embedded identity, signer, package identity, updater metadata and SHA-256. The release identity must not be inferred from a single component label.
- **Physical network behaviour:** the audit records direct DNS/TCP in cold-start/manual stop-start cases and direct connectivity checks in one full-outage case. Root cause and repeat testing remain required; do not claim absolute leak-freedom.
- **Long transport:** the two long-transport CI jobs were skipped in the recorded run. A separate long-duration transport/soak result is not established by that CI.
- **Origin/egress:** the installation test did not establish end-to-end VPN egress because the test deployment's configured SOCKS5 upstream was unavailable. Remote REG.RU relay deployment and live QUIC gateway behaviour were not covered by that VM test.
- **Independent assurance:** the formal work is an internal reproducible symbolic study, not an independent security audit or computational proof.

## 4. Compatibility and release discipline

MBD3 is mandatory in the current client/Origin path; legacy MBD1/MBD2 OPEN is rejected. Do not infer compatibility with earlier beta clients from the fact that they once supported MBD3. The exact client/Origin source revisions and their migration requirements must be checked together.

The source SHA used to build an artifact is distinct from a later documentation commit. Publish only binaries built and verified from the intended RC2 release source; never rename an artifact built from another source revision.
