# MBox v1.0.0-rc.2 — acceptance status
<!-- Document lineage: this RC2 page supersedes the corresponding 1.0.0-rc.2 candidate documentation. -->

**Source baseline:** `ebbb5a9e6e657f11d6271e8b4d1001dcccb7590c` (merge of PR #68).
**Release class:** release candidate / prerelease; not a stable release.

[Русский](ru/STATUS.md) · [Acceptance details](RC2_ACCEPTANCE.md) · [Release checklist](../RELEASE_CHECKLIST.md) · [Release notes](../RELEASE_NOTES.md)

## Summary

The RC2 source baseline includes the MBD3 client/Origin path, the RC2 recovery and Android UX work, the Origin installer changes recorded in the lab report, and the completed v3.3 formal-research checkpoint. This page separates implementation evidence from release-artifact verification and from physical/network acceptance. Passing one category does not imply the others.

## Evidence matrix

| Area | Status | Evidence and limits |
|---|---|---|
| Research publication | PASS | PR #68 merged into `develop/rc.2`; merge commit `ebbb5a9e6e657f11d6271e8b4d1001dcccb7590c`. |
| GitHub Actions | PASS for executed jobs | 14 successful checks; two `long-transport` jobs skipped. Go, race, fuzz smoke, native QUIC, Python, Android and secret scan succeeded. Skipped jobs are not a pass. |
| Lean v3.3 | PASS in pinned symbolic model | 12 claims: 11 universal trace claims and one existential honest-RESUME witness. 34 modules replayed, 77 axiom reports, 24 regression tests. No computational proof or Go/Android refinement. |
| Origin install/upgrade/restore | PASS for listed lab scenarios | Disposable Ubuntu 24.04; see [detailed report](RC2_ORIGIN_INSTALL_ACCEPTANCE.md). Not end-to-end egress or remote relay acceptance. |
| Physical Android leak audit | MIXED | Some QUIC/failover scenarios had no direct user Internet traffic observed; direct DNS/TCP was observed in cold-start/manual stop-start and one full-outage scenario. See [audit](RC2_PHYSICAL_LEAK_AUDIT.md). |
| Long transport / soak | NOT ESTABLISHED | The two recorded CI long-transport jobs were skipped. |
| RC2 distributable artifacts | NOT VERIFIED HERE | This evidence set does not establish a complete, signed and published set of RC2 client/server artifacts. Build each artifact from the exact release source and verify its embedded identity, signer and checksum before distribution. |
| Independent security audit | NOT DONE | Internal formal research is not an external audit or certification. |

## Formal research

The RC2 v3.3 package checks twelve claims against a pinned 17-rule symbolic Noise/BIND/RESUME model: eleven universal trace properties and one existential honest-RESUME witness. See [the theorem catalogue](../security/rc2/THEOREMS.md), [architecture boundary](../security/rc2/ARCHITECTURE.md) and [machine evidence](../security/rc2/evidence/v3.3/).

The model revision is recorded in `security/rc2/SOURCE_REVISIONS.json`; it is not a claim that every line of the final RC2 application has been refined to the model. The model does not establish physical leak-freedom, availability, zero-downtime recovery, computational cryptographic security or mesh properties.

## Physical network findings

The physical audit is deliberately reported as mixed, not as “no leaks”. It includes:
- tested normal QUIC and automatic QUIC/HTTPS failover scenarios without observed direct user Internet traffic;
- direct DNS/TCP before TUN establishment in a cold-start scenario;
- direct network-availability checks during one full outage;
- direct DNS/TCP during manual stop/start with Lockdown configured;
- IPv6, controlled UDP/DATAGRAM, process termination and several lifecycle combinations that remain untested.

The observations apply only to the tested device, firmware, network topology and build. See the [complete report](RC2_PHYSICAL_LEAK_AUDIT.md).

## Origin installation findings

A disposable Ubuntu 24.04 lab run exercised dependency bootstrap, interactive fresh installation, same-version upgrade, state preservation, injected service failure and explicit software restore. The test SOCKS5 upstream was unavailable, so end-to-end egress was not established. Remote REG.RU relay deployment and live QUIC gateway behaviour were not covered. The report records its tested source revision and local patch context in [RC2 Origin installation acceptance](RC2_ORIGIN_INSTALL_ACCEPTANCE.md).

## Remaining release gates

1. Build the distributable RC2 artifacts from the exact reviewed release source; verify package identity, embedded release identity, signer, version metadata and SHA-256. Do not relabel an artifact built from a different source revision.
2. Re-run physical tests for the observed direct DNS/TCP cases and the remaining IPv6/UDP/Lockdown/process lifecycle matrix.
3. Decide and record the required long-transport/soak coverage; skipped jobs are not a pass.
4. Verify the real Origin egress, live QUIC gateway and any remote relay deployment in a controlled environment.
5. Keep symbolic proof, implementation review, physical acceptance and independent audit as separate assurance categories.

The project remains a prerelease. Do not claim universal censorship bypass, anonymous egress, zero downtime, complete no-leak behaviour or independent security certification.
