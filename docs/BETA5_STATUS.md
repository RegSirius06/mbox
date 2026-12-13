> **Historical record — not an RC2 runbook.** This page preserves the design, commands and evidence from the named beta/RC1 period. For current operation use the [MBox RC2 documentation](README.md) and [RC2 acceptance status](STATUS.md).

<!-- MBOX-BETA52-DOCS -->

# MBox 1.0.0-beta.5 — pre-publication status


Implementation baseline: `17ce12c`. The maintainer reported 429 passing Python tests and passing Go checks; this is not a fresh run on the documentation commit. Origin, admin and subscriptions were upgraded on the test deployment. Native QUIC gateway was deliberately unchanged. The newly built relay was rolled back after intermittent errors; the previous relay also returned HTTP 500. Rotation is not enabled on the test deployment. HTTPS worked intermittently under restrictive networks, with high latency and unreliable calls. The root cause is unknown.

Implemented features and outstanding limitations are listed in [release notes](../RELEASE_NOTES.md). The full parallel authenticated transport race is not implemented. Controlled battery, physical leaks/Lockdown, longer sleep, installer acceptance and update notification testing remain open. Flags and individual site/detection investigations are not release blockers. Do not mark unresolved issues completed; publication does not imply milestone closure.

Signed APK, final commit, checksums and release publication must be verified separately. This is an experimental beta, not RC1.

**Release status: NOT published.**
