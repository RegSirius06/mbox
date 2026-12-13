# MBox platform support and roadmap — RC2
<!-- Document lineage: this RC2 page supersedes the corresponding 1.0.0-rc.2 candidate documentation. -->

[Русский](ru/PLATFORM_ROADMAP.md) · [Architecture](ARCHITECTURE.md) · [RC2 status](STATUS.md)


## What is delivered in this RC2 source branch

- **Android:** integrated ARM64 end-user VPN client, Android 10+, VpnService/TUN, HEV, MBD3, QUIC/HTTPS carriers and UDP modes.
- **Linux server:** Origin, CLI, optional relay and native QUIC gateway.
- **Browser Control Center:** Origin administration UI; not a browser-based VPN client.
- **Reusable Go client components:** include a limited Linux direct-HTTPS carrier path intended for desktop integration work.

## What is not delivered by this branch

- No packaged, supported Linux desktop GUI/TUI VPN release.
- No packaged Windows full-device VPN client.
- No macOS or iOS end-user client.
- No production mesh network.

The separate `develop/desktop` line is not the RC2 release branch. Do not treat work in that branch as part of this RC2 source snapshot unless it is explicitly merged and tested.

## Future engineering directions

1. Preserve the existing Go Noise/MBD3 core rather than creating a parallel protocol implementation.
2. Keep platform TUN, routing, DNS, socket protection and lifecycle integration behind platform-specific boundaries.
3. For Linux and Windows, independently validate route installation, DNS, process teardown, crash recovery, Lockdown-equivalent behaviour and physical leak captures.
4. Treat mesh as a future architecture extension. The current twelve v3.3 theorems do not prove mesh routing, multi-hop authorization or mesh key lifecycle.

This roadmap is not a commitment or release schedule. Every platform needs its own implementation and physical acceptance.
