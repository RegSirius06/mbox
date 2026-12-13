# MBox 1.0.0-rc.2 — release checklist
<!-- Document lineage: this RC2 page supersedes the corresponding 1.0.0-rc.2 candidate documentation. -->



[Русский](RELEASE_CHECKLIST.ru.md) · [Acceptance status](docs/STATUS.md) · [Release notes](RELEASE_NOTES.md)

This checklist separates work already evidenced from release gates that remain open. Do not mark an item complete from source inspection alone.

## Recorded for the current RC2 source snapshot

- [x] Research PR #68 merged into `develop/rc.2`; merge commit `ebbb5a9e6e657f11d6271e8b4d1001dcccb7590c`.
- [x] Recorded GitHub Actions run: 14 successful checks; two `long-transport` jobs skipped. Go, race, fuzz smoke, native QUIC, Python, Android and secret scan succeeded.
- [x] Lean v3.3 package merged; 12 claims `LEAN_SOURCE_PASS`, 34 modules replayed, 77 axiom reports, 24 regression tests.
- [x] Disposable Ubuntu 24.04 Origin installation/upgrade/explicit restore scenarios recorded, with the limitations in `docs/RC2_ORIGIN_INSTALL_ACCEPTANCE.md`.
- [x] Physical Android audit recorded, including its DNS/TCP observations and untested areas.

## Required before publishing RC2 binaries

- [ ] Verify that each distributable component reports the intended RC2 release identity. If component metadata or displayed labels are not aligned, handle that in a separately reviewed release-engineering change; preserve the existing `applicationId` and signer, and choose `versionCode` deliberately.
- [ ] Build fresh signed RC2 production and diagnostic APKs from the exact release commit. Verify signer certificate, package identity, versionName/versionCode, embedded VCS revision and SHA-256. Do not relabel an artifact built from another source revision.
- [ ] Verify in-place update from the intended previous release on a physical device; retain profiles, subscription state and keystore material. Test updater behaviour with Lockdown.
- [ ] Build and verify the exact Origin/relay artifacts from the same source revision. Test the real configured SOCKS5 egress and actual QUIC gateway; the recorded lab install did not verify end-to-end egress.
- [ ] Decide whether long-transport/soak jobs must run before RC2 publication; the recorded CI skipped both long-transport jobs.
- [ ] Investigate and repeat the direct DNS/TCP observations from the physical Android audit. Do not claim absolute no-leak behaviour until the relevant scenarios pass with packet-capture evidence.
- [ ] Review remaining IPv6 fail-closed, controlled UDP/DATAGRAM, LTE/handover, Doze/sleep, process termination and Lockdown scenarios. Mark untested items explicitly.
- [ ] Obtain an independent security review if the release is to claim external audit or certification. Internal Lean verification is not a substitute.

## Final publication

- [ ] Re-run the complete CI on the exact release commit and retain the run URLs.
- [ ] Run documentation/link, source-layout, secret scan, Python, Go/race, native QUIC and Android checks on the same commit.
- [ ] Review the final bilingual release notes and verify every link and artifact hash.
- [ ] Create an immutable `v1.0.0-rc.2` tag only after version metadata and signed artifacts match. Publish as a GitHub **Pre-release**.
- [ ] Attach only verified production artifacts and checksums. Never overwrite an existing published release.
- [ ] Preserve the source SHA used to build each artifact; a later documentation-only commit must not be confused with the binary's source revision.

The RC2 documentation update itself does not satisfy the metadata, signed-artifact, physical-network or long-transport gates above.
