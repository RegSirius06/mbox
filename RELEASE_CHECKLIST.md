# MBox 1.0.0-rc.1 — release checklist

[Русский](RELEASE_CHECKLIST.ru.md) · [Status](docs/STATUS.md)

- [ ] Final commit: `git diff --check`, `bash tools/secret-scan.sh`, `python3 tools/check-release-docs.py`, `python3 tools/check-source-layout.py`, `python3 -m pytest -q tests`, Go vet/race/E2E, native-quic and CI.
- [ ] MBD3-only [migration](docs/RC1_MBD3_ONLY.md), install/upgrade/rollback, profiles/keys/SQLite, explicit egress, rejected MBD2 OPEN. No production upgrade before all clients migrate.
- [ ] Physical Android acceptance and [updater](docs/RC1_UPDATER.md), Lockdown, leaks, sleep, QUIC/HTTPS, UDP, battery; FastCGI HTTP 500 and quotas.
- [ ] Isolated security testing #61, report, blocker fixes and retest. Do not claim independent audit without one.
- [ ] `bash tools/build-release-apk.sh`, original signer and SHA-256 checks, in-place upgrade from beta.5.2. versionCode 15, unchanged applicationId. Do not rename old APKs.
- [ ] Only after acceptance: review, merge, CI, immutable tag `v1.0.0-rc.1`, prerelease, APK and checksum. Fill PENDING outside Git with actual hashes and verification. Never overwrite published releases.
- [ ] Verify published update, close only verified issues. Keep Debug Tools/Event Log in RC.
