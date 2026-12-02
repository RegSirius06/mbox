# Testing — MBox 1.0.0-beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **1.0.0-beta.5.2 — prerelease candidate.** Android versionCode 14; publication requires final signed APK and acceptance. [Status and release gates](BETA52_STATUS.md).

[Русский](ru/TESTING.md) · [Checklist](../RELEASE_CHECKLIST.md) · [Evidence](BETA52_STATUS.md)

Run from the repository root and record the actual commit and environment:

```bash
git diff --check
python3 tools/check-release-docs.py
python3 tools/check-source-layout.py
bash tools/secret-scan.sh
python3 -m pytest -q tests
for d in common/noise common/controlmeta common/flowctl common/wire common/udpwire common/dgram common/mbd3 common/aptcpbridge lab/aptcp client server relay; do
  (cd "$d" && go vet . && go test -race .) || exit 1
done
MBOX_MBD3_E2E=1 MBOX_MBD3_GATEWAYS=1 MBOX_MBD3_UDP=1 go test -race -count=3 -run '^TestMBD3HTTPBothProtocols$' -timeout=10m ./server
(cd native-quic && go vet ./... && go test -race -count=1 ./...)
```

Protected adapter E2E is not real Android QUIC/Cronet. Test both released MBD2 clients and new MBD3 on the intended Origin, actual signed in-place upgrade, all transport/protocol modes, UDP, profile switching, explicit egress, subscription v2, rejected old OPEN, invalid credentials and route.

Use controlled, authorized staging for restart, QUIC loss, HTTPS errors, prolonged offline, sleep/Doze, process crash, fallback and fresh install/rollback. Observe the first useful application response and absence of physical leaks, not just state transitions. Record time to carrier loss, RESUME decision, fresh core, verified path and actual response. Keep TUN/HEV during recovery; verify STOP cancellation. Compare power/resources on matched device/network/workload, not mixed periods. Follow [physical plan](ANDROID_FAIL_CLOSED_TEST_PLAN.md).

Do not treat skipped jobs, a real reboot report, or a previous commit's CI as final release acceptance. See [status](BETA52_STATUS.md) for precise evidence and open issues.
