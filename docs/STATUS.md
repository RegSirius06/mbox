# MBox 1.0.0-rc.1 — preparation, not published

Android versionCode 15. Development branch, not an accepted release. MBD3-only and independent updater implemented; Debug Tools and Event Log retained. The published beta.5.2 remains unchanged.

## Preliminary evidence

For local commit `bd21c6c`, the maintainer confirmed 451 Python tests, Go race tests for client, server, relay, MBD3, APTCP bridge and lab, and three passing `TestMBD3HTTPIndependentSessions` E2E runs with six carrier replacements. These are not final RC APK, real Android carrier or physical security acceptance results.

## Acceptance

- [ ] Final CI, Go race, E2E, Android build and signing on the final commit.
- [ ] Physical Android sleep/Doze, QUIC/HTTPS, network, Lockdown, IPv4/IPv6/DNS/UDP leaks, updates and profile switching (#30, #31, #54).
- [ ] Installation, migration, rollback (#32), FastCGI and HTTPS (#28, #41), matched battery measurements (#29).
- [ ] Reproducible security tests in isolated staging (#61), fix blockers and retest; independent review #55 remains separate.
- [ ] Signed APK, documentation, owner review, tag and publication (#62). No tag or production upgrade before acceptance.

See [migration](RC1_MBD3_ONLY.md), [updater](RC1_UPDATER.md), [beta.5.2 history](BETA52_STATUS.md), [checklist](../RELEASE_CHECKLIST.md).
