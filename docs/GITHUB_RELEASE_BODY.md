# MBox v1.0.0-rc.2 — GitHub prerelease body (draft)
<!-- Document lineage: this RC2 page supersedes the corresponding 1.0.0-rc.2 candidate documentation. -->

> **Release candidate / prerelease. Not stable.** Do not publish this draft until the signed RC2 artifacts have been built from the exact release commit and verified.

[Русский](ru/GITHUB_RELEASE_BODY.md) · [Release notes](../RELEASE_NOTES.md) · [Acceptance status](STATUS.md)


## Highlights

- MBD3-only client/Origin path with authenticated Noise carrier and logical APTCP session.
- Unified manual/automatic reconnect and bounded recovery; optional dormant authenticated alternate carrier in Active policy.
- Android profile/subscription, notification and stability UX improvements.
- Origin installer dependency bootstrap for the exercised Ubuntu/Debian fresh-install path.
- Reproducible Lean v3.3 symbolic research: 12 claims (11 universal, one existential) for the pinned Noise/BIND/RESUME model.

## Important limitations

- RC2 is not a stable release.
- The physical Android audit has mixed results, including direct DNS/TCP observations in specific cold-start and manual stop/start scenarios. See [physical audit](RC2_PHYSICAL_LEAK_AUDIT.md).
- Two long-transport CI jobs were skipped in the recorded CI run.
- Formal results do not prove computational security, Go/Android refinement, physical leak-freedom or mesh networking.
- Before publishing RC2 artifacts, verify embedded version/build metadata, signer, package identity and checksums from the exact release source.

## Artifacts

- Production APK: **PENDING_SIGNED_APK**
- Diagnostic APK: **PENDING_SIGNED_APK**
- Production APK SHA-256: **PENDING_SIGNED_APK_SHA256**
- Diagnostic APK SHA-256: **PENDING_SIGNED_APK_SHA256**
- Source commit: **PENDING_RELEASE_COMMIT**
- Signer certificate SHA-256: **PENDING_SIGNER_CERT_SHA256**

Do not fill placeholders with guessed values. Generate hashes from the exact published files and verify them independently.
