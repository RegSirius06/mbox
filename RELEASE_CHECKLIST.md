# MBox 1.0.0-beta.5.2 — release checklist

<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](docs/BETA52_STATUS.md).

[Русский](RELEASE_CHECKLIST.ru.md) · [Release notes](RELEASE_NOTES.md)

- [ ] Owner accepts remaining critical physical leak/Lockdown, sleep, actual app traffic, fallback MBD2, network-transition and restart tests. See [acceptance](docs/BETA52_STATUS.md); record known non-blocking limitations explicitly.
- [ ] Remove temporary active CPU/RAM/battery samplers and their wiring/tests/dependencies for the public APK, retain local bounded passive Event Log (#59).
- [ ] Update actual `VERSION`, Gradle, installer version gate, mboxctl/admin, build/signer gate and tests to 1.0.0-beta.5.2, versionCode 14. Preserve `io.mbox.android`, ARM64, Android 10+, original signer. Remove private-identity notices from final active docs and draft release body only after these changes; preserve historical version references.
- [ ] `git diff --check`, `bash tools/secret-scan.sh`, `python3 tools/check-release-docs.py`, `python3 tools/check-source-layout.py`, `python3 -m pytest -q tests`; Go vet/race and E2E; native-quic separately. Check final GitHub CI, not just the previous code commit.
- [ ] Stage clean install, upgrade/rollback and mixed-client compatibility; preserve users, keys, subscriptions, backups, gateway/relay settings; verify explicit exit and no direct leaks. Verify MBD3 enabled on target Origin and MBD2 remains supported.
- [ ] Build original production-signed APK with `bash tools/build-release-apk.sh` after final commit; verify `tools/check-production-apk.sh`, checksum and in-place upgrade from published beta.5.1. Do not rename versionCode 13 APK as 5.2.
- [ ] Confirm known REG.RU HTTP 500 and provider resource risk are documented; do not claim independent audit or universal availability. Verify deployment-specific QUIC TLS trust/expiry.
- [ ] Owner review, merge, CI, new immutable tag `v1.0.0-beta.5.2`, publish as prerelease only. Fill PENDING fields outside Git from final build; attach APK and checksum. Never overwrite an existing tag or release.
- [ ] Verify updater stable/beta selection, VPN-only download, signer rejection, and Android installer. Close only verified issues; no blanket milestone closure.

Keep PENDING placeholders in the tracked draft template. Do not commit the self-referential final Git SHA or checksum of a subsequently rebuilt artifact.
