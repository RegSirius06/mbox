# MBox — v1.0.0-rc.3

> **Release candidate / prerelease. Not a stable release.**

[Русская версия](README.ru.md) · [Release notes](RELEASE_NOTES.md) · [Documentation](docs/README.md) · [Security](security/README.md) · [Contributing](CONTRIBUTING.md)


MBox is a self-hosted VPN system with an Android client, a trusted Origin server, optional HTTPS/FastCGI and QUIC ingress, subscription delivery and configured SOCKS5 egress. The current RC3 source path uses MBD3 over an authenticated Noise carrier and a logical APTCP session.

See the [RC3 changes](RC3_CHANGELOG.md), [local results](RC3_TEST_REPORT.md) and [device acceptance](RC3_HOME_ACCEPTANCE.md) for transport settings, Lockdown pause, separate traffic reports and relay maintenance. The engineering reports are in Russian.

## RC3 at a glance

- **One logical session, replaceable carrier.** MBD3 carries the logical APTCP session above QUIC/HTTP3 or HTTPS/Cronet. An ordinary authenticated carrier replacement can preserve established TCP streams; it is not multipath and does not guarantee zero interruption.
- **Unified recovery.** Manual reconnect, automatic recovery and planned promotion use one activation owner. RC3 can prepare one dormant authenticated alternate carrier in Active mode; promotion still requires authenticated RESUME and logical liveness verification.
- **Bounded recovery.** Retry windows and the overall recovery budget are finite. After repeated authenticated RESUME rejection, the client may start a fresh logical session; old TCP streams cannot survive a fresh session.
- **UDP.** Association control stays in the reliable logical mux. Payload may use authenticated QUIC DATAGRAM or STREAMS fallback. UDP remains best-effort; strict DATAGRAM mode may drop packets when unavailable.
- **Android UX.** RC3 adds profile/subscription workflow improvements, stability guidance, notification settings and quick-settings entry points. Android scheduling, Doze, Lockdown and OEM behaviour remain platform constraints.
- **Origin operations.** The installer includes dependency bootstrap for the tested Ubuntu/Debian path and explicit backup/restore operations. See the acceptance report for its exact scope.
- **Formal research.** Lean v3.3 checks twelve claims against a pinned 17-rule symbolic Noise/BIND/RESUME model: eleven universal trace claims and one honest-RESUME reachability witness. This is not a proof of the executable implementation.

Subscription JSON v1 is no longer served; use v2. Subscription schema versions (`v1`/`v2`) are distinct from the MBD3 wire generation and the application release number.

## Components and platform scope

- **Android:** Android 10+, ARM64, package `io.mbox.android`; the Android client is part of the MBox RC3 release line.
- **Origin:** Linux server that authenticates MBD3 sessions, enforces account and explicit egress policy, and forwards to configured SOCKS5 exits. MBD1/MBD2 OPEN is rejected.
- **Ingress:** optional HTTPS/FastCGI relay (including a separately operated REG.RU shared-hosting deployment) and QUIC gateway. They are ingress paths, not final egress.
- **Web Control Center:** browser-based administration panel for Origin. It is part of the RC3 administration stack; it is not a browser VPN client.
- **Desktop:** this RC3 branch is not a packaged Windows/Linux GUI release. A separate desktop development line must be evaluated independently.

## Security and known limitations

The formal results are symbolic and tied to the pinned model. They do not prove computational security, Go/Android refinement, physical leak-freedom, availability, traffic indistinguishability, SOCKS5 exit security or mesh networking.

The physical Android audit found scenarios with no direct user Internet traffic and other scenarios with direct DNS/TCP observations, especially around cold start/manual stop-start and one full outage. Do not claim absolute no-leak behaviour. Long-transport CI jobs were skipped in the recorded run. The tested Origin install did not verify end-to-end egress because its test SOCKS5 upstream was unavailable.

## Start here

- [User guide](docs/GETTING_STARTED.md)
- [Origin installation and operations](docs/SERVER_QUICKSTART.md) · [operator handbook](docs/ORIGIN_OPERATIONS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [RC3 acceptance and remaining gates](docs/STATUS.md)
- [RC3 release notes](RELEASE_NOTES.md)
- [Security overview](security/README.md)
- [RC2 theorem catalogue](security/rc2/THEOREMS.md)

Never publish profiles, subscription URLs, PSKs, private keys, HMAC keys, databases or raw diagnostic logs. Use the private vulnerability-reporting path for security issues.
