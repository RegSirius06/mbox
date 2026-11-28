# MBox 1.0.0-beta.5 — integration status (NOT published)

This is **not RC1**, a stable release or proof of all 20 milestone issues.

## Changed in the current working tree

- Android: release-signed `io.mbox.android`, `versionCode=12`, recovery grace 15 minutes; local direct profile catalog with a single active selection and pending Connect guard. Legacy selected-profile migration is best-effort and fails closed on collisions.
- Ingress: QUIC/HTTP3 and HTTPS/REG.RU remain; Origin has explicit DK and KZ egress, no fallback to an implicit default route. Direct profiles without `egress_id` need refreshing.
- Noise: MBD2 with explicit device and exit; old empty/MBD1 OPEN is rejected.
- Security: authenticated control MAC is mandatory even with obsolete config flags.
- HTTPS: periodic three-minute authenticated keepalive was removed from fully idle sessions. **The first request after Origin expiry needs a live 5/15/30 minute test** before production deployment.
- Production Stage1 Origin and subscriptions have been updated and tested for DK/KZ. **The latest integration changes have only been applied on the Arch workstation**, not deployed to Origin/REG.RU/Android.

## Blocking/unfinished

- FastCGI HTTP 500 on REG.RU: no verified root cause or mod_fcgid staging test; worker recycling not implemented as the requested configurable UI option.
- AUTO parallel candidate/commit, full bounded recovery and failure-safe network switching have not passed the required acceptance matrix.
- HTTPS idle and DOWN-only; Android screen-off/Doze, battery and full DNS/IPv4/IPv6/UDP leak testing require physical evidence.
- Native QUIC and Gradle signed Android assembly were not executed against the latest integration patch in the supplied snapshot.
- Rollback should be coordinated across Origin, QUIC gateway, subscription generator, and signed Android APK; do not deploy the new protocol changes piecemeal.

Historical beta.4.4 documents are retained for traceability. The 24 linked docs are **not** an attestation of beta.5 implementation completeness.
