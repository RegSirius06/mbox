# MBox Android — 1.0.0-rc.1

<!-- MBOX-RC1-DOCS -->
> **1.0.0-rc.1 — release candidate in preparation (not published).** Android versionCode 15; publication requires final signed APK and acceptance. [Status and release gates](../docs/STATUS.md).

Android uses MBD3/APTCP only. Transport AUTO retains QUIC/HTTPS selection and logical session recovery.

[Русский](README.ru.md) · [User guide](../docs/GETTING_STARTED.md)

Android 10+ (API 29), ARM64, `io.mbox.android`, versionCode 15. QUIC and HTTPS, manual/AUTO transport, on-demand QUIC DATAGRAM for UDP, EN/RU UI, local direct profiles and subscriptions. See [architecture](../docs/ARCHITECTURE.md).

From repository root run `python3 -m pytest -q tests` and `GO111MODULE=on go test ./client ./server ./relay`. Java 17 and the configured Android SDK/NDK are required. Production signing uses the original key: set `MBOX_RELEASE_KEYSTORE`, `MBOX_RELEASE_KEY_ALIAS`, `MBOX_RELEASE_SIGNER_SHA256` and run `bash tools/build-release-apk.sh`. Gradle assembly alone is not a signed release. Follow [release checklist](../RELEASE_CHECKLIST.md). Never publish debug/lab builds or keystores.
