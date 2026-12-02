# Android release engineering — MBox 1.0.0-beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](BETA52_STATUS.md).

Public target: versionName 1.0.0-beta.5.2 / versionCode 14. The commands and filenames below still refer to the private 5.1 identity. Complete #59, update source/release gates, remove active samplers, then build a fresh artifact with the original signer and SHA-256 verification. Never publish a renamed old APK.

[Русский](ru/ANDROID_RELEASE_ENGINEERING.md) · [Checklist](../RELEASE_CHECKLIST.md)

**Identity:** `io.mbox.android`, `versionName=1.0.0-beta.5.1`, `versionCode=13`, Android 10+ ARM64. The APK contains `lib/arm64-v8a/libmbox.so` and `libmboxquic.so`, without debug endpoint/certificate assets.

From the repository root after the final commit, using the original production key and a trusted signing-certificate SHA-256 pin:

```bash
bash tools/build-release-apk.sh
bash tools/check-production-apk.sh dist/release/MBox-1.0.0-beta.5.1-android-arm64.apk
(cd dist/release && sha256sum -c MBox-1.0.0-beta.5.1-android-arm64.apk.sha256)
```

Signing variables and SDK requirements: [Android README](../android/README.md). Keep the key outside Git; enter the password locally. The script refuses overwriting an existing APK. Archive the previous build and verify in-place installation and profile/Keystore preservation. Insert actual hashes into the GitHub release text outside the checkout after building. Never publish debug/lab APKs.

The [historical beta.4.3 runbook](RELEASE_ENGINEERING_BETA43.md) is preserved for reference, not current release identity.
