# MBox 1.0.0-beta.5.1 — release checklist
[Русский](RELEASE_CHECKLIST.ru.md) · [Release notes](RELEASE_NOTES.md)

- [ ] Verify the final commit, CI, `VERSION`, Android `io.mbox.android`, versionCode 13, ARM64, Android 10+.
- [ ] Run `git diff --check`, `bash tools/secret-scan.sh`, `python3 tools/check-release-docs.py`, `python3 tools/check-source-layout.py`, `python3 -m pytest -q tests`.
- [ ] Run Go race/vet for common/dgram, common/noise, client, server, relay and native-quic separately; record actual results.
- [ ] Review bilingual guides, migration and known limitations; close only completed issues. Milestone closure is independent of publication.
- [ ] Build with `bash tools/build-release-apk.sh` using the original production signer; verify `tools/check-production-apk.sh`, actual SHA-256 and in-place installation.
- [ ] Smoke-test QUIC/HTTPS/AUTO, refreshed profiles and explicit exits. Do not claim physical leak, battery or long sleep tests passed without evidence.
- [ ] Record deployed component versions, backups, known REG.RU HTTP 500 and disabled test-deployment rotation.
- [ ] After owner review merge the branch, check CI and create a new `v1.0.0-beta.5.1` tag on the final SHA (do not overwrite tags). Prepare EN/RU release body, fill PENDING fields from evidence, attach signed APK and checksum and mark prerelease.
- [ ] Verify stable/beta selection, modal update dialog on each foreground visit, VPN-only APK download, signer rejection, and Android installation after publication. Never publish secrets, tokens or debug/lab APKs.

Keep PENDING placeholders in the tracked release-body templates; generate the final release text outside the Git tree after the final commit is built. In the published notes, substitute the actual tag commit, APK SHA-256 and signature verification result. Never commit a checksum or commit ID that refers to a subsequently rebuilt artifact or to the commit containing itself.
