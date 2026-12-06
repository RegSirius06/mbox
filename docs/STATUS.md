# MBox 1.0.0-rc.1 — acceptance status

Android versionCode 15, ARM64. Release candidate, not stable. As of 2026-12-06 the matched Origin and diagnostic Android APK passed a basic maintainer field check. Publication is a separate operation. Earlier published betas remain unchanged and wire-incompatible with final RC.1.

## Recorded results

| Stage | Result and scope |
|---|---|
| Handshake/RESUME formal model | 13/13 verified; source lemma independently checked; [report](../security/formal/RESULTS.md) |
| Local/relay model | 10/10 verified, including independently checked source lemma; [report](../security/formal/LOCAL_RELAY_REFINEMENT.md) |
| Source correspondence | Conditional manual argument and tests, not whole-binary machine verification; [refinement](../security/formal/REFINEMENT_FINAL_RC1.md) |
| Linux dynamics | At `54997cd12b9de31c53e8d67e6cc57615fe26042b` the maintainer reported PASS for builds, vet, race, 458 pytest, finite models, reference vectors, E2E and key exhaustion; separate 15-minute control/record/query fuzz runs passed. |
| Further dynamics | On the lab tree with subsequent test patches: foreign UID, resource lifecycle, one million expired IDs, hostile-relay E2E (3 runs), authenticated promotion (20), five-minute soak (1438 TCP rounds, 241 UDP exchanges). These are lab results, not production metrics. |
| Final code builds | At `175a9886624488fb05ab9579e38559e4cb1518d8` both APKs passed signature, SHA-256, diagnostic marker and embedded VCS checks; linux/amd64 Origin built from the same clean revision. |
| Real Origin update | `deploy-origin-root.sh` successfully replaced Origin and CLI; SQLite test restore succeeded, users and keys preserved, doctor and running binary hash checked. This is not a clean install or induced installer-failure test. |
| Android field check | Maintainer confirmed QUIC and HTTPS, AUTO, Wi-Fi/mobile transition, return to QUIC, airplane-mode network wait/recovery, video and subscription refresh. Not equivalent to packet capture, long sleep or preservation of every established TCP stream. |
| Subsequent update | `41fd0eddd40e6d5592529ee02906f91553e33299`: CI 7/7 executed jobs, both unsigned APK variants, interactive installer `--upgrade-origin` 10/10, two accounts preserved, VCS and running executable hash verified; maintainer built both signed APKs and connected via QUIC. Fresh install, live rollback and long post-sleep operation are not yet established. |

## Before stable

- Longer RC operation, sleep/Doze, live TCP streams across physical handover, battery (#29, #54).
- Physical IPv4/IPv6/DNS/UDP and Always-on/Lockdown (#30); full updater matrix (#31).
- Fresh installation and induced failure/rollback (#32); controlled FastCGI metrics (#28) and HTTPS repeatability (#41).
- Internal study (#61) is not an independent audit. Record remaining limits; do not turn a deferred task into a claimed successful test.
- Owner approves RC publication (#62), verifies artifacts and actual source revision. If documentation-only commits follow the tested build, distinguish artifact source SHA from tag SHA or rebuild/reverify on the tag. Stable after RC operation requires a new version/versionCode.

See [migration](RC1_MBD3_ONLY.md), [Origin](ORIGIN_OPERATIONS.md), [updater](RC1_UPDATER.md), [security overview](../security/README.md) and [checklist](../RELEASE_CHECKLIST.md).
