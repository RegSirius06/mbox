# MBox 1.0.0-beta.5.2 — release checklist

<!-- MBOX-BETA52-DOCS -->
> **1.0.0-beta.5.2 — prerelease candidate.** Android versionCode 14; publication requires final signed APK and acceptance. [Status and release gates](docs/BETA52_STATUS.md).

[Русский](RELEASE_CHECKLIST.ru.md) · [Release notes](RELEASE_NOTES.md)

- [ ] Owner accepts remaining critical physical leak/Lockdown, sleep, actual app traffic, fallback MBD2, network-transition and restart tests. See [acceptance](docs/BETA52_STATUS.md); record known non-blocking limitations explicitly.
- [x] Remove temporary active CPU/RAM/battery sampling and retain the passive Event Log in source (#59).
- [x] Set source identity to 1.0.0-beta.5.2, versionCode 14; preserve app ID and signing gate. Final tests and signed APK are separate.
- [ ] `git diff --check`, `bash tools/secret-scan.sh`, `python3 tools/check-release-docs.py`, `python3 tools/check-source-layout.py`, `python3 -m pytest -q tests`; Go vet/race and E2E; native-quic separately. Check final GitHub CI, not just the previous code commit.
- [ ] Stage clean install, upgrade/rollback and mixed-client compatibility; preserve users, keys, subscriptions, backups, gateway/relay settings; verify explicit exit and no direct leaks. Verify MBD3 enabled on target Origin and MBD2 remains supported.
- [ ] Build original production-signed APK with `bash tools/build-release-apk.sh` after final commit; verify `tools/check-production-apk.sh`, checksum and in-place upgrade from published beta.5.1. Do not rename versionCode 13 APK as 5.2.
- [ ] Confirm known REG.RU HTTP 500 and provider resource risk are documented; do not claim independent audit or universal availability. Verify deployment-specific QUIC TLS trust/expiry.
- [ ] Owner review, merge, CI, new immutable tag `v1.0.0-beta.5.2`, publish as prerelease only. Fill PENDING fields outside Git from final build; attach APK and checksum. Never overwrite an existing tag or release.
- [ ] Verify updater stable/beta selection, signer rejection, and Android installer. For RC.1 verify the new [direct updater acceptance matrix](docs/RC1_UPDATER.md) (#31); published beta.5.2 remains VPN-only. Close only verified issues; no blanket milestone closure.

Keep PENDING placeholders in the tracked draft template. Do not commit the self-referential final Git SHA or checksum of a subsequently rebuilt artifact.
