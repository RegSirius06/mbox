# MBox Android — 1.0.0-beta.5
[Русский](README.ru.md) · [User guide](../docs/GETTING_STARTED.md)

Android 10+ (API 29), ARM64, `io.mbox.android`, versionCode 12. QUIC and HTTPS, manual/AUTO transport, on-demand QUIC DATAGRAM for UDP, EN/RU UI, local direct profiles and subscriptions. See [architecture](../docs/ARCHITECTURE.md).

From repository root run `python3 -m pytest -q tests` and `GO111MODULE=off go test ./client ./server ./relay`. Java 17 and the configured Android SDK/NDK are required. Production signing uses the original key: set `MBOX_RELEASE_KEYSTORE`, `MBOX_RELEASE_KEY_ALIAS`, `MBOX_RELEASE_SIGNER_SHA256` and run `bash tools/build-beta5-production-apk.sh`. Gradle assembly alone is not a signed release. Follow [release checklist](../RELEASE_CHECKLIST.md). Never publish debug/lab builds or keystores.
