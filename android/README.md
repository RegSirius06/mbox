# MBox Android — RC2 source documentation
<!-- Document lineage: this RC2 page supersedes the corresponding 1.0.0-rc.2 candidate documentation. -->

[Русский](README.ru.md) · [User guide](../docs/GETTING_STARTED.md) · [Architecture](../docs/ARCHITECTURE.md) · [Release engineering](../docs/ANDROID_RELEASE_ENGINEERING.md)


Android is the integrated end-user VPN client in this source tree. The current path is MBD3/APTCP only. AUTO selects between protected QUIC/HTTPS carriers and uses the unified recovery supervisor. Application UDP can use the on-demand authenticated QUIC DATAGRAM lane or the permitted reliable-stream fallback.

## Platform and package

- Android 10+; ARM64 (`arm64-v8a`).
- Application ID: `io.mbox.android`.
- Product release identity: MBox `v1.0.0-rc.2`. Android `versionCode 16` is a monotonic package counter, not the product release version.
- Before distribution, verify the signed APK, package identity, embedded version, source revision and SHA-256.

## RC2 behaviour

The Android service owns VpnService/TUN, HEV and the local Go core. It verifies the authenticated MBD3 path before presenting the connected state. Manual and automatic recovery share one activation path; Active policy can prepare one dormant alternate carrier. Passive policy avoids periodic liveness maintenance while idle. Neither mode guarantees background execution or zero interruption.

Profiles and HTTPS subscriptions are managed in the application. The local Event Log is exported by the user; no automatic raw-log upload is intended. Review and sanitize exported diagnostics before sharing.

## Development checks

The repository's CI runs Python, Go/race, native QUIC and Android build checks. Use [Testing](../docs/TESTING.md) and [RC2 acceptance](../docs/STATUS.md) for the recorded evidence and untested areas. Java 17 and the configured Android SDK/NDK are required for Android builds. Production signing material must remain outside Git.
