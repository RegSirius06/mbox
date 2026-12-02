# MBox platform support and roadmap

<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](BETA52_STATUS.md).

> **1.0.0-beta.5.1:** signed Android ARM64 app includes QUIC and HTTPS. See [current status](STATUS.md).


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
- Next RC/stable: further protocol decisions after acceptance; removal of MBD2 is not promised.
- Stable 1.0.0: reliability and security acceptance before claiming stability.
- After 1.0.0: per-app split tunneling ([#44](https://github.com/RegSirius06/mbox/issues/44)), DIRECT IP/domain rules via subscriptions ([#45](https://github.com/RegSirius06/mbox/issues/45)), UI polish ([#46](https://github.com/RegSirius06/mbox/issues/46)). No target milestone yet.
