# MBox v1.0.0-rc.1 — release notes

<!-- MBOX-RC1-DOCS -->
> **1.0.0-rc.1 — release candidate (prerelease), not stable.** Android versionCode 15. [Acceptance status](https://github.com/RegSirius06/mbox/blob/v1.0.0-rc.1/docs/STATUS.md).

[Русский](https://github.com/RegSirius06/mbox/blob/v1.0.0-rc.1/RELEASE_NOTES.ru.md)

Android 10+, ARM64, `io.mbox.android`. Release candidate for field testing; not stable.

## Changes

- MBD3: one logical APTCP session above the authenticated Noise carrier; ordinary QUIC/HTTPS replacement can preserve established TCP streams and UDP associations. No multipath or zero-outage guarantee.
- Transport AUTO races available protected QUIC/HTTPS candidates at initial selection and recovery, even during QUIC cooldown. Only the first authenticated winner opens a carrier. Adaptive QUIC cooldown (30/60/120/300 s with jitter), two separated successful checks and final preflight govern promotion from healthy HTTPS; scheduled failback is disabled while Android sleeps.
- Recovery: three consecutive rejected RESUMEs (404/410 after authenticated preflight) trigger a local budget decision to try a fresh MBD3 session. This is not authenticated proof of logical-session loss. General recovery has five windows and a 28 min 40 s target elapsed budget, subject to Android scheduling; full physical offline waits for network events instead. Active health checks wake on outer error/new traffic; 10 s active probe interval and 10 s timeout are policy parameters, not SLA.
- MBD3 is mandatory; MBD2 fallback and protocol selection removed. Manual QUIC/HTTPS excludes transport fallback.
- UDP: association control stays in the reliable logical mux; packet payload is sent on the active carrier, using authenticated QUIC DATAGRAM or STREAMS fallback. In-flight UDP can be lost/reordered. Strict DATAGRAM mode may drop UDP; no physical-network UDP bypass.
- Origin requires MBD3. MBD1/MBD2 OPEN is rejected. Subscription v2, explicit `egress_id`, authenticated control, application ID and publisher signing identity remain.
- Android: existing profiles/subscriptions, EN/RU UI, manual local Event Log export, direct physical-network updater and signed APK verification retained; Android Lockdown blocks direct updates. Temporary periodic CPU/RAM/battery instrumentation has been removed; passive event and connection diagnostics remain. The home footer displays the installed APK version and release type (Alpha/Beta/RC/Stable/Lab), without a network request.

## Upgrade and known limitations

Upgrade in place with the original signer, do not delete profiles. See [migration](https://github.com/RegSirius06/mbox/blob/v1.0.0-rc.1/docs/RC1_MBD3_ONLY.md), [acceptance](https://github.com/RegSirius06/mbox/blob/v1.0.0-rc.1/docs/STATUS.md) and [checklist](https://github.com/RegSirius06/mbox/blob/v1.0.0-rc.1/RELEASE_CHECKLIST.md).

**Breaking change from beta:** Noise prologue, control-key derivation and RESUME binding were hardened. Upgrade client and Origin together, including migration from beta.5.2. Older clients may need manual installation of the official signed APK. Direct updater requests reveal the physical IP to GitHub; Android Lockdown remains enforced.

RC.1 also hardens private Android IPC and APTCP boundaries and bounds key/counter lifecycles. The internal study includes Tamarin symbolic proofs, finite models, manual source refinement and dynamic testing; it is not an independent audit or a proof of every program property.

Field smoke testing confirmed QUIC, HTTPS, network handover, recovery from airplane mode and subscription refresh. Long-term stability, physical leak/Lockdown tests, battery and REG.RU FastCGI quotas require separate evidence. No guarantee of uninterrupted traffic, universal availability or operation with an unavailable SOCKS exit. See the acceptance checkpoint.

## APK variants and verification

- Recommended RC APK (hidden Debug Tools): `MBox-1.0.0-rc.1-android-arm64.apk`
- SHA-256: `PENDING_SIGNED_APK_SHA256`
- Optional APK (without Debug Tools): `MBox-1.0.0-rc.1-android-arm64-no-diagnostics.apk`
- SHA-256: `PENDING_NO_DIAGNOSTICS_APK_SHA256`
- Git SHA: `PENDING_FINAL_GIT_SHA`
- Verification: `PENDING_FINAL_VERIFICATION`

Both APKs are signed variants of the same app, not separate installations. In both, save the local Event Log via Settings → Bug reporting → Export event logs, then attach it to a GitHub issue or the appropriate Telegram topic with a description of the bug. No automatic reporting or clearing on export. The updater selects the first APK; a later RC update can restore Debug Tools. Stable is planned without Debug Tools and with Event Log export.
