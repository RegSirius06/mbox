# MBox Android — 1.0.0-beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **1.0.0-beta.5.2 — prerelease candidate.** Android versionCode 14; publication requires final signed APK and acceptance. [Status and release gates](../docs/BETA52_STATUS.md).

Android AUTO prefers MBD3/APTCP with MBD2 compatibility fallback. Transport AUTO is separate; MBD3 can preserve logical TCP/UDP associations across ordinary carrier replacement.

[Русский](README.ru.md) · [User guide](../docs/GETTING_STARTED.md)

Android 10+ (API 29), ARM64, `io.mbox.android`, versionCode 14. QUIC and HTTPS, manual/AUTO transport, on-demand QUIC DATAGRAM for UDP, EN/RU UI, local direct profiles and subscriptions. See [architecture](../docs/ARCHITECTURE.md).

From repository root run `python3 -m pytest -q tests` and `GO111MODULE=on go test ./client ./server ./relay`. Java 17 and the configured Android SDK/NDK are required. Production signing uses the original key: set `MBOX_RELEASE_KEYSTORE`, `MBOX_RELEASE_KEY_ALIAS`, `MBOX_RELEASE_SIGNER_SHA256` and run `bash tools/build-release-apk.sh`. Gradle assembly alone is not a signed release. Follow [release checklist](../RELEASE_CHECKLIST.md). Never publish debug/lab builds or keystores.
