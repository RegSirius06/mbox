# Android release engineering — MBox 1.0.0-beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **1.0.0-beta.5.2 — prerelease candidate.** Android versionCode 14; publication requires final signed APK and acceptance. [Status and release gates](BETA52_STATUS.md).

Build the release with the original signer, verify the SHA-256 and do not rename a previous APK.

[Русский](ru/ANDROID_RELEASE_ENGINEERING.md) · [Checklist](../RELEASE_CHECKLIST.md)

**Identity:** `io.mbox.android`, `versionName=1.0.0-beta.5.2`, `versionCode=14`, Android 10+ ARM64. The APK contains `lib/arm64-v8a/libmbox.so` and `libmboxquic.so`, without debug endpoint/certificate assets.

From the repository root after the final commit, using the original production key and a trusted signing-certificate SHA-256 pin:

```bash
bash tools/build-release-apk.sh
bash tools/check-production-apk.sh dist/release/MBox-1.0.0-beta.5.2-android-arm64.apk
(cd dist/release && sha256sum -c MBox-1.0.0-beta.5.2-android-arm64.apk.sha256)
```

Signing variables and SDK requirements: [Android README](../android/README.md). Keep the key outside Git; enter the password locally. The script refuses overwriting an existing APK. Archive the previous build and verify in-place installation and profile/Keystore preservation. Insert actual hashes into the GitHub release text outside the checkout after building. Never publish debug/lab APKs.

The [historical beta.4.3 runbook](RELEASE_ENGINEERING_BETA43.md) is preserved for reference, not current release identity.
