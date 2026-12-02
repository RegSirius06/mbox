# MBox v1.0.0-beta.5.2 — draft release notes

<!-- MBOX-BETA52-DOCS -->
> **1.0.0-beta.5.2 — prerelease candidate.** Android versionCode 14; publication requires final signed APK and acceptance. [Status and release gates](https://github.com/RegSirius06/mbox/blob/v1.0.0-beta.5.2/docs/BETA52_STATUS.md).

[Русский](https://github.com/RegSirius06/mbox/blob/v1.0.0-beta.5.2/RELEASE_NOTES.ru.md)

Android 10+, ARM64, `io.mbox.android`. Public prerelease after acceptance, not stable/RC.

## Changes

- MBD3: one logical APTCP session above the authenticated Noise carrier; ordinary QUIC/HTTPS replacement can preserve established TCP streams and UDP associations. No multipath or zero-outage guarantee.
- Transport AUTO and protocol AUTO are separate. Protected authenticated candidate preflight, one selected carrier, adaptive QUIC cooldown (30/60/120/300 s with jitter) and two separated successful checks before failback plus final preflight. HTTPS remains the preference during QUIC cooldown where applicable.
- Recovery: three consecutive rejected RESUMEs (404/410 after authenticated preflight) trigger a local budget decision to try a fresh MBD3 session. This is not authenticated proof of logical-session loss. General recovery has five windows and a 28 min 40 s target elapsed budget, subject to Android scheduling; full physical offline waits for network events instead. Active health checks wake on outer error/new traffic; 10 s active probe interval and 10 s timeout are policy parameters, not SLA.
- Protocol AUTO: after three failed fresh MBD3 core starts on an awake, unchanged network, try MBD2 using the same profile/egress and Noise authentication. No deliberate interruption of healthy sessions to switch protocol. Manual MBD3 or MBD2 excludes protocol fallback. Manual QUIC/HTTPS excludes transport fallback.
- UDP: association control stays in the reliable logical mux; packet payload is sent on the active carrier, using authenticated QUIC DATAGRAM or STREAMS fallback. In-flight UDP can be lost/reordered. Strict DATAGRAM mode may drop UDP; no physical-network UDP bypass.
- Shared Origin supports old MBD2 clients when enabled; MBD3 requires an enabled compatible Origin. Subscription v2, explicit `egress_id`, authenticated control, same application ID and publisher signing identity remain. MBD1 and pre-beta.5 wire formats are unsupported.
- Android: existing profiles/subscriptions, EN/RU UI, manual local Event Log export, update dialog and signed VPN-only APK download retained. Temporary periodic CPU/RAM/battery instrumentation has been removed; passive event and connection diagnostics remain. The home footer displays the installed APK version and release type (Alpha/Beta/RC/Stable/Lab), without a network request.

## Upgrade and known limitations

Upgrade in place with the original signer, do not delete profiles. See [migration](https://github.com/RegSirius06/mbox/blob/v1.0.0-beta.5.2/docs/BETA52_MIGRATION.md), [acceptance](https://github.com/RegSirius06/mbox/blob/v1.0.0-beta.5.2/docs/BETA52_STATUS.md) and [checklist](https://github.com/RegSirius06/mbox/blob/v1.0.0-beta.5.2/RELEASE_CHECKLIST.md).

REG.RU FastCGI HTTP 500, CPU/worker quotas and HTTPS comfort during restrictive networks remain open. No guarantee of uninterrupted application traffic or universal network availability. An unavailable SOCKS egress is not cured by a transport or protocol change. Physical leak/Lockdown, long sleep, matched power measurements and independent security review remain incomplete. See the acceptance checkpoint.

## Artifact verification

- APK: `MBox-1.0.0-beta.5.2-android-arm64.apk`
- SHA-256: `PENDING_SIGNED_APK_SHA256`
- Git SHA: `PENDING_FINAL_GIT_SHA`
- Verification: `PENDING_FINAL_VERIFICATION`
