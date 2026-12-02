# beta.5.2 stabilization candidate (private, not a published release)

<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](BETA52_STATUS.md).

Base bb3cf886171c. Issues #33, #36, #41, #54, #57, #58.

- On ordinary carrier loss retain APTCP; no new supervisor or wire extension.
- Fresh authenticated preflight followed by HTTP OPEN 404/410 three consecutive times exhausts a local resume budget. This is not authenticated evidence of missing logical state. A fresh MBD3 attempt may replace a still-existing logical session; this trade-off bounds an otherwise prolonged recovery after Origin reboot. A single status cannot do this.
- On general exhaustion use existing Android core cleanup and capped retries; explicit profile-switch failure remains fail-closed. No TUN teardown during recovery. Offline waits remain event driven. Wall deadline plus Android elapsed-time guard; no wake locks or alarms. Timers cannot guarantee execution while Android suspends the process.
- Wake logical health on initial outer error or first application stream. Active logical probe interval 10 s (existing 10 s probe timeout); idle cadence unchanged. This is a proposed threshold, not a measured SLA. Do not equate time between log errors with a continuous outage.
- QUIC cooldown: 30/60/120/300 s with jitter; HTTPS short preference in recovery, two separated successful authenticated probes before failback plus final preflight. Existing one-owner carrier switch and protected sockets retained. A planned switch can still briefly interrupt traffic.
- Android AUTO prefers MBD3, after three failed fresh native-core starts on an awake, unchanged network tries MBD2 with existing authentication, transport mode and route. No protocol switch during an established healthy session. Forced modes never fallback. AUTO resets on fresh network epoch/manual start/profile switch; no preference migration from private experimental flag. MBD2 is a compatibility fallback, not an alternate egress. A network adversary able to block MBD3 can induce this locally authorized fallback; force MBD3 to prohibit it. Both modes require Noise authentication.
- No changes to server/relay/upstream library. HTTP 500 root cause remains open; compare REG.RU error journal with client events.
- Keep active resource instrumentation ONLY for repeat private acceptance. Public beta.5.2 still requires removal of resource samplers, versionCode 14, versionName 1.0.0-beta.5.2, original signer and final acceptance. Documentation is being prepared separately.

## Acceptance plan and evidence
1. Run full unit/race/CI, legacy client/server integration, MBD3 E2E with gateways + UDP.
2. Reboot authorized test Origin while connected; new authenticated MBD3 without user interaction. Repeat with screen off and resume. Record time to first useful application traffic, not only CARRIER_RESUMED. Existing TCP cannot survive destroyed server state.
3. Block/unblock QUIC with working HTTPS; no repeated unnecessary promotion, no core restart on ordinary handover. Inject intermittent 500, timeouts, loss/reorder; no busy loops. Compare time to actual response during whitelist periods.
4. Full offline, physical network change, sleep/wake, Stop, manual Retry, profile switch, invalid credentials/route, forced protocols; verify TUN and leak-free behavior physically.
5. MBD3 disabled/unavailable with valid MBD2; AUTO falls back, forced MBD3 does not. Both unavailable -> bounded backoff. No automatic alternate egress. Legacy clients remain supported.
6. Compare energy/resources against bb3cf886171c under matched workload. If unacceptable, revert candidate and adjust limits before release. Retain private APK and rollback using same version/signature.

## Observed results, 2 December 2026

450 Python tests and client/server race tests passed; three protected-adapter E2E runs passed (six carrier replacements, TCP/UDP associations preserved). Origin service restart: 6.276 s from CARRIER_LOST to CONNECTED, three OPEN 404, fresh MBD3 core, no recorded manual stop/start. Full VPS reboot: maintainer reports automatic reconnection; separate log/timing not available. See [acceptance checkpoint](BETA52_STATUS.md) for exact evidence and unfinished tests.
