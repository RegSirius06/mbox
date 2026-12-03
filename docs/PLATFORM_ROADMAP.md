# MBox platform support and roadmap

<!-- MBOX-RC1-DOCS -->
> **1.0.0-rc.1 — release candidate in preparation (not published).** Android versionCode 15; publication requires final signed APK and acceptance. [Status and release gates](STATUS.md).

> **1.0.0-beta.5.2:** signed Android ARM64 app includes QUIC and HTTPS. See [current status](STATUS.md).


[Русский](ru/PLATFORM_ROADMAP.md)

## Today

- **Android (arm64):** supported public beta, Android 10+, integrated VpnService/TUN, QUIC/HTTPS and DATAGRAM.
- **Linux:** MBox origin/relay and Go components exist, but there is **no officially packaged desktop full-device VPN client**.
- **Windows / macOS / iOS:** no supported end-user full-device MBox VPN package at this time.

Native QUIC over UDP extends MBox beyond access-restricted mobile networks. It is potentially useful as a conventional VPN outer transport on any platform with working UDP connectivity. However, this does not mean that compiling the Android APK for desktop is possible or that Linux/Windows support is already complete.

## Minimal engineering route (subject to testing)

1. Preserve the existing Go Noise/MBox framing, flow control, session, UDP forwarding and QUIC gateway; avoid a parallel implementation of the protocol.
2. Define a small platform-facing interface for encrypted transport, socket protection/routing, DNS and TUN I/O. Reuse the Go core as far as the current process architecture permits.
3. **Linux first:** TUN device + routes/DNS + minimal executable/CLI, starting with manual HTTPS/QUIC selection. Test teardown and leak behavior.
4. **Windows next:** use an appropriate supported TUN driver/integration and configure routing and DNS. Require signed installers/drivers as applicable.
5. **macOS/iOS later:** evaluate the necessary Apple Network Extension permissions and distribution rules. Do not promise availability before checking those constraints.
6. Restore Auto failover and comprehensive leak protections separately on each platform. Android `VpnService.protect()` and Cronet integration do **not** port unchanged.

This is a roadmap, not a commitment or release schedule. Cross-platform contributions are welcome if they reuse the core and include platform-specific networking tests.

## Release direction

- beta.5.2: MBD3/APTCP stabilization, MBD3 preferred by Android AUTO, MBD2 compatibility fallback.
- 1.0.0-rc.1 (development): MBD2 removed from client and Origin, independent updater, explicit migration before deployment; QUIC/HTTPS AUTO and developer diagnostics retained. Keep UI changes modest. Complete outstanding reliability checks and security testing before publishing the candidate.
- Stable 1.0.0: publish a separate signed build after RC acceptance and field feedback; remove developer-only screens and diagnostic switches while preserving security, recovery and ordinary connection status. Recheck the final artifact; critical findings require a new candidate.
- After 1.0.0: per-app split tunneling ([#44](https://github.com/RegSirius06/mbox/issues/44)), DIRECT IP/domain rules via subscriptions ([#45](https://github.com/RegSirius06/mbox/issues/45)), UI polish ([#46](https://github.com/RegSirius06/mbox/issues/46)). No target milestone yet.
