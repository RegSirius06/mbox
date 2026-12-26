# MBox 1.0.0-rc.3 · release checklist

[Русский](RELEASE_CHECKLIST.ru.md) · [Status](docs/STATUS.md)

- [ ] For shared Caddy check `--shared`, the site and subscriptions on 443, the separate listener and rollback. Test actual sessions for other applications.
- [ ] Record the exact source SHA. Check clean tree, release identity, secret scans, links and formatting.
- [ ] Obtain green CI for that revision including Go, race, fuzz, native QUIC, AF_UNIX gateways, Python, Android and long transport. Review Lint findings.
- [ ] Repeat Lean in the dedicated Ubuntu lab, retain axiom reports and run the Go trace comparison. Obtain independent review before making any external audit claim.
- [ ] Sign the APK with the original certificate. Check pin, ARM64, package, versionCode 17, embedded SHA, APK contents and SHA-256. Upgrade RC2 preserving profiles and Keystore. Verify download with VPN on and off and denial under Lockdown.
- [ ] Disclose DNS exposure on force-stop and partial network coverage (#65, #66). Check Samsung sleep separately.
- [ ] Verify traffic totals, filters, clear, both private exports and CPU, latency, memory and battery against RC2.
- [ ] Build matched Origin, QUIC and relay. Disclose the limits of migration testing (#67). Back up before any upgrade.
- [ ] Verify rotation status and dry run in the panel. Check issuance, refresh, quotas and recovery with a separate v2 test subscription.
- [ ] Check bilingual notes and replace all pending fields. Attach only verified files and checksums, recording their source revision. Publish v1.0.0-rc.3 as a prerelease only after acceptance. Never overwrite published assets.

## After RC3 publication, before the stable release

- [x] The operator confirmed completion of the 72-hour REG.RU trial on their deployment, including HTTPS and independent QUIC checks.

## Changes since RC3

- [ ] Exercise a clean install, upgrade from RC3 and backup restoration on a test VPS. Compare panel and CLI results including a refused operation. Check expiry and quotas on a test account.
- [ ] Verify a signed update over RC3 with profiles and keys intact, repeat onboarding, sleep recovery and network changes. Measure time to first successful transfer. Repeat after loss and restoration of both paths.
- [ ] Run local checks and CI with Unix sockets available. Repeat Go trace comparison and Lean replay on the final commit. Keep a sanitized report.
- [ ] Review sanitized Android and panel screenshots and build the handbook. Prepare version, new versionCode, signing, hashes and release copy in a separate step after acceptance.
