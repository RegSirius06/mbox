# RC2 stability and Android UX — acceptance

Development overlay for `004d8fffb8780f788c9e5ae70e601b698fb4b7e1`.
Do not publish under a new release tag until the complete acceptance passes.

## Intended client behavior

- Passive removes the periodic logical authenticated PING timer on Android. Startup,
  application demand, explicit wake/manual recovery and authenticated resume still
  use existing probes. Required APTCP/HTTP/QUIC traffic and downstream polling are
  not disabled. A detached or expired logical session can still require a fresh
  session. Do not force-disconnect a healthy background transfer on screen-off.
- Active uses a bounded authenticated PING interval (20 s idle / 10 s with flows,
  jittered) and bounded retries during screen-off when Android permits networking.
  HTTPS standby preflight is best-effort, not a second logical session or a promise
  of persistent NAT state. Existing QUIC failback validation and backoff remain.
- Recovery checks both eligible paths in parallel, with a bounded preference for
  the previous path and QUIC. Only the chosen authenticated path may resume the
  existing APTCP session; no competing RESUMEs. Manual reconnect leaves TUN/HEV
  in place, but logical session continuity requires successful authenticated resume.
- A local stability offer appears after three unexpected established losses within
  five minutes, at most daily; opening the notification opens MBox and requires
  confirmation. A diagnostic-only action posts the same notification.
- Profile groups are keyed by saved subscription ID; selection still goes through
  the existing service/profile transaction. Preflight measurements use existing
  protected gateways, one candidate at a time per batch. Independent tests are
  disabled in Android Lockdown; profile keys travel only through a child stdin pipe.
  Results are authenticated Origin response time, not ICMP or egress latency/IP.
- First-run setup does not reset existing installations; updates remain governed
  by the current prerelease fallback selection. No new server or wire format.

## Physical acceptance (not established by source checks)

1. #46: day/night, RU/EN, large text, fresh install, guide skip/reopen, Android
   update of RC1 with existing subscriptions; test grouped selection while VPN is
   both connected and stopped, duplicate names, local imports and subscription refresh.
2. Tap persistent and stability notifications (cold/warm app); manual reconnect
   during connected, recovering and failed states; repeat taps; long/short QS tile.
3. Compare LTE/Wi-Fi idle and active event logs, foreground/background traffic,
   screen-off, Doze, airplane mode, loss of QUIC, recovery through HTTPS and return
   to QUIC. Confirm no periodic logical PING in passive idle; measure battery and
   bytes in both modes. Record recovery reason, p50/p95 and logical-session loss.
4. Test diagnostic notification and current/profile batch QUIC/HTTPS measurements;
   cancellation, missing QUIC, unreachable endpoints, network change, Lockdown.
   Check that the active profile, TUN, credentials and server session count do not
   change during independent preflight tests.
5. #30: physical interface packet captures for IPv4/IPv6/DNS/UDP and Always-on /
   Lockdown during handover, failures, recovery, profile probes and manual reconnect.
6. #32: clean staged VPS install, upgrade from existing deployment, injected failed
   upgrade and real rollback. Do not use production as a destructive test target.
7. Run complete Go/Android/Python CI including formal refinement mapping review,
   both diagnostic APK variants, and signed RC1-to-RC2 update. Close issues only
   after evidence is recorded. Version identifiers and release artifacts are a
   separate acceptance step; this overlay intentionally leaves RC1 identity intact.
