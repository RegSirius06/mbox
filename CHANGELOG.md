# Changelog

## 1.0.0-rc.3 · prerelease · 2026-12-17

Transport settings, Lockdown pause, journal snapshot, separate traffic accounting and opt-in relay restarts. Device acceptance is pending. [RC3](RC3_CHANGELOG.md)


<!-- MBOX-RC2-DOCS -->
## 1.0.0-rc.2 — unified recovery, Android UX and formal research / 2026-12-13

- **MBD3 recovery:** manual reconnect, automatic recovery and planned carrier promotion share one activation owner. The client can prepare one dormant authenticated alternate carrier in Active mode; it is single-use, generation-checked and never carries application payload before promotion.
- **Session continuity:** the logical APTCP session is kept separate from the QUIC/HTTPS physical carrier. Authenticated RESUME is required before a replacement carrier is accepted. Recovery is bounded; after repeated authenticated RESUME rejection a fresh logical session may be started, and old TCP streams cannot be preserved across that fresh session.
- **Android UX:** profile/subscription workflow, localized guidance, notification settings, stability recommendations and quick-settings entry points were updated. These changes do not override Android Doze, Lockdown or OEM scheduling.
- **Origin installer:** dependency bootstrap was added for the exercised Ubuntu/Debian fresh-install path. Explicit upgrade, backup and software restore operations remain separate; the installation report documents the tested scenarios and limits.
- **Security research:** the RC2 v3.3 Lean package and compact evidence were merged by PR #68. It checks 12 claims over the pinned 17-rule symbolic Noise/BIND/RESUME theory: 11 universal trace claims and one existential honest-RESUME witness. This is not a computational proof or a Go/Android refinement proof.
- **CI:** the recorded merged-PR run had 14 successful checks and two skipped `long-transport` jobs. Go tests/race, fuzz smoke, native QUIC, Python, Android and secret scan succeeded.
- **Physical audit:** Android leak testing recorded both clean tested QUIC/failover scenarios and direct DNS/TCP observations in other scenarios. Absolute leak-freedom is not claimed; see the RC2 physical audit.
- **Compatibility:** MBD3 remains mandatory; legacy MBD1/MBD2 OPEN is rejected. Subscription JSON v2, MBD3 protocol generation and the release number are separate version dimensions.


<!-- MBOX-RC1-DOCS -->
## 1.0.0-rc.2 — field-tested candidate (publication separate)

MBD3-only, unified QUIC/HTTPS recovery; hardened Noise, control keys, RESUME, nonce/key budgets and private IPC. **Wire-incompatible with beta.** VPN-independent updater respecting Lockdown, SHA-256, signer and version checks; corrected dialog. versionCode 16. Two signed RC.1 variants, with and without diagnostics. Internal formal/dynamic tests and basic production smoke testing recorded; see [status](docs/STATUS.md) and [security](security/README.md) for limitations.

## 1.0.0-beta.5.2 — published prerelease

Source identity and Android versionCode 14; temporary resource samplers removed. MBD3/APTCP preferred by Android AUTO, logical stream preservation across ordinary carrier replacements, UDP associations, automatic Retry after Origin loss, MBD2 compatibility fallback, earlier failure detection and adaptive QUIC failback. 450 Python tests and three E2E runs passed on `9a020e908702`; see [acceptance](docs/BETA52_STATUS.md) for remaining risks. Home footer shows the installed version and release type.

## 1.0.0-beta.5.1 — public prerelease

Stability release: indefinite bounded recovery, adaptive QUIC failback, parallel transport preflight, passive HTTPS and core lifecycle fixes, DATAGRAM epoch guard, diagnostics and signed in-app updates. Coalesced VPN notification and profile emoji/selection marker. Short device/Origin acceptance passed; long-term and physical security tests remain open. See [release notes](RELEASE_NOTES.md).

## 1.0.0-beta.5 — public beta

- **AUTO and recovery:** QUIC preference, HTTPS fallback after QUIC failure, a five-second transport activation budget, automatic recovery stops after five unsuccessful cycles, and failure diagnostics. A QUIC failback probe is scheduled every 30 minutes when conditions permit, without first disconnecting working HTTPS. Manual modes remain available. A full parallel race between authenticated transport candidates is not implemented.
- **HTTPS:** event-driven operation removes periodic keepalive in full idle, with on-demand recovery and less background activity. Background notifications may be delayed; long idle and post-expiry recovery require field testing.
- **UDP:** the separate authenticated, on-demand QUIC DATAGRAM lane retains replay protection and reliable-stream fallback in AUTO UDP mode. Manual STREAMS-only and DATAGRAM-only remain diagnostic modes. TCP and control messages use reliable streams.
- **Android:** simplified profile screen, local direct profiles and subscriptions, selected connection switching, improved dialogs and English/Russian localization. Bounded local event journal with export and clearing, plus transport diagnostics. Logs are not uploaded automatically.
- **Routing and protocol:** mandatory MBD2 Noise OPEN, explicit `egress_id`, no implicit default exit, and mandatory authenticated control messages. Subscriptions issue profiles with explicit exits. MBD2 is not the HTTP subscription API version.
- **Server and operations:** updated Origin, administration panel, subscription generator and operator tools. Source includes optional FastCGI worker rotation; it should remain disabled by default. Explicit upgrades and backup procedures remain available.

See [known limitations](RELEASE_NOTES.md).

## 1.0.0-beta.4.4 — on-demand UDP DATAGRAM, routed exits and release hardening / 2026-11-21

- Per-lane authenticated QUIC DATAGRAM for application UDP: on-demand start, idle expiry, monotonic rekey epochs with independent AEAD contexts, replay protection, fallback to streams. No periodic DATAGRAM keepalive.
- Hidden UDP developer choice: AUTO (default), STREAMS only, DATAGRAM only; control/TCP remain reliable. Android power/reconnect improvements and profile chooser polish.
- Subscription v2 with authenticated `egress_id` and origin-allowlisted SOCKS5; stable subscription v1 for beta.4.3 and default exit. Field-verified DK and KZ.
- Admin SSH access, exit-label and country-exit management; hardened egress configuration permission (`root:mbox 0640`). `install.sh --check` read-only; origin/gateway/frontend updates separate.
- Known issues: REG.RU FastCGI CPU/worker resource risk unresolved; Android battery profiling and physical-network leak matrix pending. See [release notes](RELEASE_NOTES.md).

<!-- MBOX_BETA43_DOCS10 -->
## 1.0.0-beta.4.3 — Android, administration and installer update / 2026-11-17

- Android: redesigned user interface, profiles/subscriptions screens, English/Russian language selection, Android system day/night theme and corrected button contrast; custom MBox app icon.
- Notification behavior: open MBox, Disconnect action, optional in-VPN GitHub Releases update alerts; seven-tap read-only diagnostics.
- Web administration: dashboard navigation; optional explicitly configured HTTPS domain while SSH tunnel remains recommended. No live REG.RU CPU provider API integration.
- First-install `install.sh` interaction and optional REG.RU FastCGI wizard with dry-run and explicit DEPLOY; managed relay deploy/rollback can recycle stale FastCGI workers.
- Unified source version `1.0.0-beta.4.3`, Android versionCode=10. Existing deployed origin must be upgraded **separately**; UI and documentation updates are not a production upgrade.
- No intentional Noise/wire format, origin API or provisioning schema changes. Beta prerelease, not RC1; physical leak audit and all release acceptance checks are not claimed complete.

## 1.0.0-beta.4.2 — web administration and subscriptions / 2026-11-15

- **New web admin panel:** routine user management, expiry, concurrent-session limits, PSK rotation, subscription issuance/revocation and HTTPS ingress endpoints without direct SSH/`mboxctl` use. Batch actions, read-only diagnostics, and browser configuration editing with validation, backups and apply logic. The CLI remains for recovery and advanced tasks; a full 1:1 web UI mapping of every `mboxctl` command is **not claimed**.
- **Persistent HTTPS subscriptions:** dynamic provisioning, one stable primary link per user on repeated viewing, token counts/revocation and configurable public URL (`/api/v2` supported). Changing the public path requires redistributing previously issued URLs.
- **Android:** up to 12 subscriptions with up to 12 profiles each, endpoint selection, independent refresh/caching and existing direct `mbox://` support. Android 10+, ARM64, `versionCode=9`.
- **Compatibility:** older direct profiles continue to connect through HTTPS/FastCGI. Old QUIC provisioning fails with the current endpoint's changed TLS trust configuration; refresh the profile to use QUIC. A Noise/wire protocol incompatibility is not established.
- **Operator-tested:** web UI and public subscription endpoint, config/Caddy route update, HTTPS subscription import and connection, and in-place APK upgrade preserving app data.
- **Known limits:** QR preview and Android/web UI need work; traffic quotas and registered-device limits are absent; multi-ingress failover and long soak/leak/Lockdown tests remain pending. Beta prerelease, not RC1.

See [beta.4.2 release notes](RELEASE_NOTES.md).

## 1.0.0-beta.4.1 — prerelease candidate

- Authenticated Noise framePing/pong liveness with a deadline; Android VERIFYING and RECOVERING stages, gateway/HEV watchdog and TUN-preserving reconnect.
- Same server wire protocol and HTTPS-only profiles as beta.4; native QUIC CI and TLS tests. Operator TLS rotation tooling provided but not installed.
- Production APK uses Auto without exposing manual transport selection; old debug-mode overrides are ignored.
- Maintainer reported five passing connection/recovery scenarios; independent physical leak capture, signed-APK acceptance and long soak remain pending.

## 1.0.0-beta.4 — Android beta / 2026-11-13

- Direct QUIC/HTTP3 (external UDP to a VPS gateway), with MBox records inside HTTP/3 streams rather than QUIC DATAGRAM.
- Auto prefers QUIC and reconnects via HTTPS/Cronet on failure or network change; no multipath or seamless flow migration.
- Application UDP carried through authenticated/encrypted MBox frames on both HTTPS/TCP and QUIC paths; production `enable_udp` no longer depends on developer mode.
- Release Android ARM64 APK with a simplified UI, per-profile `transport.quic_url` + `transport.quic_ca_pem`, and pinned permanent signing identity.
- 110 Python tests passed, signed APK was built and installed. Wi-Fi QUIC and restricted MTS/MegaFon HTTPS verified on debug; comprehensive signed-APK field testing, Tele2, packet capture, and long soak remain open.
- The test QUIC certificate expires 2026-12-07; operator renewal and client trust updates required.

See [beta 4 release notes](RELEASE_NOTES.md).

## Unreleased: 1.0.0-beta.4 (draft)

- Forward application UDP through MBox, including UDP-over-HTTPS/TCP via REG.RU.
- Add a direct native QUIC/HTTP3 gateway (HTTP/3 streams, not QUIC DATAGRAM).
- Add Android Auto selection and QUIC → HTTPS fallback on reconnection.
- Harden the QUIC systemd unit with DynamicUser/NoNewPrivileges and validate reconnection.
- Field-test HTTPS, QUIC and Wi-Fi/LTE transition; report one successful MegaFon test.
- **Before publication:** include QUIC in the signed release APK and verify the installed release build. Root cause of the 2026-11-12 FastCGI failure remains unknown.

## 1.0.0-beta.3 — 2026-11-05 (experimental prerelease)

- **Breaking change vs published beta.2.1:** with strict `cmac` enabled on origin, the published beta.2.1 Android APK cannot authenticate HTTP UP/DOWN/CLOSE control requests. Noise records and PSK profiles are unchanged; beta.2.2 builds with `cmac` remain compatible.
- Session-bound `cmac` rejects forged ACK, counter, max and CLOSE mutations through untrusted HTTP frontend in strict mode.
- Incremental credential map updates avoid whole-map copies for single-user operations.
- P1 origin hardening: bounded concurrent requests; early relay HMAC-header rejection; amortized replay nonce TTL cleanup; strict canonical control query parser and fuzz checks.
- Reversible root-managed VPS deployment; release-signature pinned-certificate gate; Android `versionCode=6` / CLI/version alignment.
- Single-device field check under active mobile allow-list restrictions on 2026-11-05: connection and Telegram worked through unchanged REG.RU relay. No physical packet capture or multi-day soak was completed.
- Remains experimental TCP-only transport, not a completed security audit or claim of universal DPI compatibility. See `RELEASE_NOTES.md`.

## 1.0.0-beta.2.1 — 2026-11-02

This development branch keeps the beta.2 Noise wire generation and focuses on network robustness, diagnostics, a less obvious public-network fingerprint and real Android lifecycle behavior. It is not yet a tagged release.

### Network and Android reliability

- added stage-oriented diagnostics from DNS/TCP/TLS/ALPN/HTTP through MBox OPEN, Noise and tunnel establishment;
- added bounded A/AAAA fallback for the Go diagnostic stack and dual-stack IPv4/IPv6 Android TUN routing;
- fixed HTTP/2 enablement for the custom Go transport and added response/header bounds plus redirect denial;
- added non-VPN underlying-network monitoring, wait-for-network behavior and immediate reconnect on real Wi-Fi/mobile handover;
- added stable per-installation `device_id` authenticated inside Noise OPEN; a new session supersedes stale sessions from the **same device** after hard disconnects without evicting other devices using the same client account;
- raised the default per-session stream quota from 64 to 128 after a real-device Telegram/Instagram/YouTube stress run reached 64 concurrent streams while idle cleanup was observed to release them normally;
- added pre-auth OPEN concurrency/rate limits and more explicit OPEN rejection diagnostics.

### Public HTTPS / fingerprint

- Android public HTTPS now defaults to bundled **Chromium Cronet** through an authenticated loopback bridge; Noise, MUX, ACK/replay and flow control remain in Go;
- HTTP/2 is enabled and QUIC is intentionally disabled for the first rollout;
- added `cronet` / `go` A/B profile selection and deterministic camouflage mode for controlled captures;
- added fingerprint regression tooling that detects accidental fallback to the Go public HTTP stack;
- real-device validation confirmed Cronet + HTTP/2 + Noise + ordinary app traffic on unrestricted connectivity.

The goal is to remove the conspicuous Go TLS/HTTP implementation fingerprint and present a coherent Chromium-derived app networking stack. **This is not a claim of exact Chrome impersonation or universal DPI bypass.** A browser-vs-MBox packet fingerprint comparison is still an open qualification task.

### Security and provisioning

- server static Noise key is loaded once at startup and permission-checked;
- Noise counters fail closed at exhaustion;
- secret-bearing HTTPS provisioning moved from query parameters to URL fragments while legacy imports remain accepted;
- invalid/unauthorized OPEN continues to return generic camouflage responses; expensive pre-auth handshakes are now bounded.

### Field-test status

`1.0.0-beta.2.1` has **not yet been field-tested during active mobile white-list restrictions**. The public shared-hosting/FastCGI path and MBox wire semantics used by previously working deployments are preserved, so no compatibility regression is currently expected on networks where the older deployment already worked; this is an engineering expectation, not a fresh carrier result.

MegaFon remains unresolved. Historical observation showed the `.fun` frontend itself could fail on MegaFon before MBox was involved, while the same class of setup was reachable on MTS/T2. A controlled `.fun` vs `.ru` test on the same REG.RU shared-host backend/IP/TLS configuration is planned. A `.ru` domain is a hypothesis for broader operator allow-list treatment, not a guaranteed fix.

## 1.0.0-beta.2

Noise-only security, reliability, low-resource operation, subscription control and flow-diversification beta.

Highlights:

- replaced the custom handshake/KDF/record crypto with `Noise_NKpsk0_25519_AESGCM_SHA256` and removed legacy downgrade support;
- verified Noise interoperability against an independent vector;
- added fresh responder ephemeral DH/forward secrecy and direct Noise transport cipher-state use;
- reliable DOWN request sequence / ACK / exact encrypted replay after lost HTTP responses;
- strict serialized DOWN ordering across GET polls and POST piggyback delivery;
- bounded/chunked fair UP scheduling and per-stream WINDOW flow control;
- stochastic padding, batch sizes, Noise-message boundaries and active poll timing;
- bounded writer queues, deadlines, rate/session/stream/memory quotas;
- immediate active-session revocation after disable/revoke/PSK rotation/expiry;
- per-profile concurrent-session limits, unlimited mode, expiry and renewal without recreating credentials;
- configurable low-memory server limits and `mboxctl resources`;
- unprivileged hardened systemd service and reduced journal write volume;
- real backup test-restore/integrity validation and upstream health checks;
- transactional Android provisioning with server-key fingerprint confirmation and persisted desired VPN state;
- optional Verified App Links/QR provisioning support;
- packaged REG.RU decoy site with explicit opt-in deployment and configurable API paths;
- documented sing-box `127.0.0.1:2080` routing handoff;
- race/fuzz/replay/order/full-duplex/slow-stream/multi-GB transport tests and expanded CI.

Browser TLS impersonation is deliberately not claimed in beta.2; native Go TLS/HTTP characteristics remain visible. See `docs/STEALTH.md`.

## 1.0.0-beta.1

First beta release of MBox.

Highlights:

- multiplexed encrypted transport over non-streaming HTTP intermediaries
- authenticated per-device provisioning
- retry, deduplication, buffering and frame reordering
- Android VpnService client with automatic reconnect
- SOCKS integration and downstream Hysteria2 routing
- SQLite-backed user management with `mboxctl`
- REG.RU FastCGI relay generation and deployment tooling
- server-originated optional cover traffic
- safe installer/update/migration workflow
- destructive reinitialization with automatic backup
