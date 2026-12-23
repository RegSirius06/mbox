# MBox handbook

[Русский](ru/README.md) · [Project](../README.md) · [Android downloads](https://github.com/RegSirius06/mbox/releases)

This guide follows source version 1.0.0-rc.3 (prerelease). For an installed server use the documentation at the matching Git tag.

## Choose your starting point

- **I have a link.** [Connect my phone](FIRST_CONNECTION.md) and check that traffic flows.
- **I run the server.** [Start from an empty VPS](FIRST_SERVER.md) and issue a personal link.
- **I already run MBox.** [Pick an installer action](INSTALLER.md) and plan an upgrade.

## Daily use

| Task | Guide |
| --- | --- |
| Set GB and prepaid credit | [Billing periods](PERIODS.md) · [Subscription compatibility](COMPATIBILITY.md) |
| Select a transport, adjust notifications or view traffic | [Android](GETTING_STARTED.md) |
| Manage accounts, expiry dates and devices | [Web panel](ADMIN.md) · [CLI](MBOXCTL_REFERENCE.md) |
| Issue or revoke a private link | [Subscriptions](MBOX_SUBSCRIPTIONS.md) |
| Check server health and restore service | [Operations](ORIGIN_OPERATIONS.md) · [Network diagnostics](NETWORK_DIAGNOSTICS.md) |
| Maintain relay workers or certificates | [REG.RU](REG_RU_SHARED_HOSTING.md) · [QUIC TLS](QUIC_TLS_ROTATION.md) |

## Technical reference

- [Architecture](ARCHITECTURE.md) · [Network compatibility](NETWORK_COMPATIBILITY.md) · [UDP](UDP.md)
- [Lean results and verification](LEAN.md) · [Security boundaries](SECURITY.md)
- [Build the app](../android/README.md) · [Testing](TESTING.md) · [Contribute](../CONTRIBUTING.md)

[Development guide](CODE_LAYOUT.md)
