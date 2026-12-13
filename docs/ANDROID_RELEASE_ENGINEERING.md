# Android release engineering — MBox 1.0.0-rc.2
<!-- Document lineage: this RC2 page supersedes the corresponding 1.0.0-rc.2 candidate documentation. -->

[Русский](ru/ANDROID_RELEASE_ENGINEERING.md) · [Android README](../android/README.md) · [RC2 checklist](../RELEASE_CHECKLIST.md)


## RC2 application identity

- Application ID: `io.mbox.android`.
- Minimum supported Android version: Android 10+.
- ABI: ARM64 (`arm64-v8a`).
- Product release identity: `1.0.0-rc.2`.
- The production signer and its certificate pin must remain unchanged unless a separately reviewed key-rotation plan is approved.

This page records the Android RC2 build and verification requirements. It does not replace a build from the exact release source or APK validation.

## Required RC2 build gate

Before producing a distributable RC2 APK, a separate source change must synchronise:
- root `VERSION`;
- Android Gradle `versionName` and the deliberately chosen `versionCode`;
- CLI and installer version strings;
- APK build and production-check scripts;
- updater/release asset naming and any displayed version strings;
- the browser Control Center label, if it is intended to show the release identity.

Then, from the exact reviewed release commit:
1. Build production and diagnostic variants with the original production signer.
2. Verify package ID, versionName, versionCode, ABI, embedded VCS revision and required native libraries.
3. Verify signer certificate against the trusted pin and calculate SHA-256.
4. Test in-place installation over the intended previous release, preserving app data, profiles, subscriptions and Keystore state.
5. Test updater behaviour with Android Lockdown enabled and disabled.
6. Publish only the exact verified files and checksums; never rename an RC1 APK to RC2.

The existing RC1 commands and artifact names are historical evidence. Do not copy historical version strings into an RC2 release body. See [RC2 acceptance status](STATUS.md) and [release checklist](../RELEASE_CHECKLIST.md).
