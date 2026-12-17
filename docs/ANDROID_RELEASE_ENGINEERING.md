# Android release engineering — MBox 1.0.0-rc.3

[Русский](ru/ANDROID_RELEASE_ENGINEERING.md) · [Android README](../android/README.md) · [RC3 checklist](../RELEASE_CHECKLIST.md)


## RC3 application identity

- Application ID: `io.mbox.android`.
- Minimum supported Android version: Android 10+.
- ABI: ARM64 (`arm64-v8a`).
- Product release identity: `1.0.0-rc.3`.
- The production signer and its certificate pin must remain unchanged unless a separately reviewed key-rotation plan is approved.

This page records the Android RC3 build and verification requirements. It does not replace a build from the exact release source or APK validation.

## Required RC3 build gate

Verify RC3 and Android `versionCode 17` consistently before signing.
- root `VERSION`;
- Android Gradle `versionName` and the deliberately chosen `versionCode`;
- CLI and installer version strings;
- APK build and production-check scripts;
- updater/release asset naming and any displayed version strings;
- the browser Control Center label, if it is intended to show the release identity.

Then, from the exact reviewed release commit:
1. Build one release APK using the original production signer.
2. Verify package ID, versionName, versionCode, ABI, embedded VCS revision and required native libraries.
3. Verify signer certificate against the trusted pin and calculate SHA-256.
4. Test in-place installation over the intended previous release, preserving app data, profiles, subscriptions and Keystore state.
5. Test updater behaviour with Android Lockdown enabled and disabled.
6. Publish only the exact verified files and checksums; never rename an RC1 APK to RC3.

The existing RC1 commands and artifact names are historical evidence. Do not copy historical version strings into an RC3 release body. See [RC3 acceptance status](STATUS.md) and [release checklist](../RELEASE_CHECKLIST.md).

Run `bash tools/build-release-apk.sh` for lintRelease, assembly and DEX checks before and after signing. The APK and SHA-256 go to dist/release. Manual TXT export includes notification details and probe RTT. App traffic stays in a separate JSON file. Debug and lab remain development builds.

Test Back on both sides of API 33, tile consent on both sides of API 34, user-authorized VPN startup and Always-on. Three local lint exceptions cover compatibility entry points and the VPN service declaration. The systemExempted service requires a configured VPN. No exact alarm permission is needed.
