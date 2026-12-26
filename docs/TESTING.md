# Testing — MBox 1.0.0-rc.3

[Русский](ru/TESTING.md) · [Checklist](../RELEASE_CHECKLIST.md) · [Acceptance status](STATUS.md)


Run checks from the exact reviewed source commit and record the commit SHA, tool versions, platform and environment. The commands below are a general CI/local verification outline; use the workflow for the authoritative job configuration.

```bash
git diff --check
python3 tools/check-release-docs.py
python3 tools/check-source-layout.py
bash tools/secret-scan.sh
python3 -m pytest -q tests
for d in common/noise common/controlmeta common/flowctl common/wire common/udpwire common/dgram common/mbd3 common/aptcpbridge lab/aptcp client server relay; do
  (cd "$d" && go vet . && go test -race .) || exit 1
done
(cd native-quic && go vet ./... && go test -race -count=1 ./...)
```

Android builds require the configured Java/Android SDK/NDK environment. A successful CI build is not a signed production artifact. Verify the exact APK signer, package identity, versionName/versionCode, VCS revision and checksum separately.

## RC2 evidence recorded

The merged PR CI run recorded 14 successful checks and two skipped `long-transport` jobs. Go tests/race, fuzz smoke, native QUIC, Python, Android and secret scan succeeded. The two skipped jobs do not establish long-duration transport/soak behaviour.

Lean v3.3 verification is separate from application CI. It checks the pinned symbolic source model, not Go/Android refinement. See [formal evidence](../security/rc2/evidence/v3.3/) and [the theorem catalogue](../security/rc2/THEOREMS.md).

## Physical and staging tests

Use controlled, authorized staging for carrier loss, QUIC/HTTPS failures, prolonged offline, sleep/Doze, process termination, manual stop/start, fresh install/upgrade/restore and explicit egress. Observe actual application traffic and packet captures, not only UI state transitions. Record the first useful application response, carrier path, RESUME decision, fresh-core transition and physical IPv4/IPv6/DNS/UDP traffic.

The RC2 physical audit is mixed: some failover scenarios showed no direct user Internet traffic, while other scenarios showed direct DNS/TCP. The Origin installation test did not verify end-to-end egress because its test SOCKS5 upstream was unavailable. See [status](STATUS.md).

Never mark a skipped job or untested device scenario PASS. Do not claim a universal no-leak property from a unit test, CI result or symbolic proof.

## Panel acceptance on a test VPS

Verify backup recovery first. Compare the [command table](ADMIN.md) with the CLI on the same configuration. Use a disposable user and equivalent starting state for changes. Compare persisted effects or service status because the panel redacts output.

1. Repeat the 24-hour simulation with seed 1. Compare counters with `sudo mboxctl cover simulate --hours 24 --seed 1`.
2. Request 80 recent lines. Compare visible events with `sudo mboxctl logs --lines 80`. Check that addresses and secrets remain hidden.
3. Set a test user's expiry to two days from now. Verify via `sudo mboxctl user show ID`. Cancel another change at confirmation and verify the date again.
4. On your relay only, use 12 requests, concurrency 1, 1 request per second and a 5-second timeout. Compare counts and status codes with the [CLI example](MBOXCTL_REFERENCE.md). Zero rate must be rejected before dispatch.
5. Record the SHA, outcome, expected and actual state. Remove the test account. Keep raw output, secrets and links private.
