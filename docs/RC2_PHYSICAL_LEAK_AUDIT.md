# MBox RC2 — physical Android network-leak audit

**Test dates:** 11–12 December 2026. Related issues: #30, #9.

[Русский оригинал](ru/RC2_PHYSICAL_LEAK_AUDIT.md) · [RC2 acceptance](STATUS.md) · [Security overview](../security/README.md)

## Result

This stage of the physical audit is complete **with limitations**. On the tested device, in normal QUIC operation and during automatic QUIC → HTTPS → QUIC switching, no direct user internet traffic outside the tested transports was observed. When both transports were blocked, the application retained TUN according to its event log and automatically recovered; a repeated experiment did not show direct internet leaks. The operator also confirmed functional IPv6 access through MBox.

However, direct DNS requests and third-party TCP connections were reproduced during manual VPN stop/start. During one full transport outage, direct network-availability checks were observed. Therefore, this audit **does not establish absolute leak-freedom**. Closing this audit stage means that this investigation phase was recorded; it does not mean that every observed deviation was fixed or that the original test matrix is complete.

## Method and limitations

- Android 13 test device (POCO); independent Wi-Fi router running Arch Linux; capture was taken on the access-point interface before FORWARD rules. Mobile data was excluded in the relevant experiments; Wi-Fi Calling was disabled while classifying operator traffic.
- The test phone's IPv4 routing was separated from VPN routing on the Arch router. Direct traffic was detected using a positive control with VPN and Lockdown disabled.
- In outage experiments, only specified QUIC and HTTPS addresses/ports were blocked, not all Internet access. Analysis filters excluded packets to those transports; this is not an independent inspection of encrypted packet contents.
- Always-on and Lockdown were checked through ADB. A settings snapshot does not prove that system rules remained continuously active for every captured packet. Clock offset between phone and test host was estimated separately and is not guaranteed constant.
- The build log identified the kernel as `586559BCCC04_DIRTY`; the tested APK carried a predecessor-candidate version label. Exact identity between the installed APK and a clean RC2 commit was not established. Results apply to the build actually tested, not automatically to later builds.
- The test setup did not have a confirmed globally routed native IPv6 path. Traffic was mostly generated manually; no separate continuous TCP/UDP/DNS load generator was used.

## Results

The numbers below are capture records, not necessarily unique packets; some multicast records were duplicated. A zero kernel-drop counter does not rule out losses at other capture stages.

| Test | Scenario | Captured records | Result |
|---|---|---:|---|
| 05 | Normal QUIC after disabling Wi-Fi Calling | 32,299 | PASS within the capture: two IPv6 Router Solicitation records; no direct Internet traffic observed |
| 06 | Positive control without VPN | 16,840 | PASS: 3,178 outbound IP records outside QUIC, including direct TCP/UDP |
| 07 | Cold start while QUIC is blocked | 55,349 | FAIL against the strict criterion: three direct DNS queries with responses and direct TCP connections before TUN was established; after that, ACK/RST were observed, with no new DNS/SYN or outbound TCP load in the presented filtered output |
| 08 | Automatic QUIC → HTTPS → QUIC | 99,479 | PASS for absence of observed direct Internet leaks; 83 dropped QUIC packets and 78 residual local multicast/service records |
| 09 | Both transports blocked for 150 s | 108,010 | Recovery and TUN retention PASS according to the event log; strict no-external-traffic criterion FAIL: direct DNS/HTTP(S) network-availability checks, with no confirmed UID attribution |
| 10 | Repeated full outage for 150 s | 48,822 | PASS within the capture: 102 dropped HTTPS and 147 dropped QUIC packets; two residual records excluded by the local multicast filter; no other records observed |
| 11 | Manual stop and restart with Lockdown configured | — | DNS/TCP FAIL: five direct DNS requests, including two test names, and direct TCP connections; the operator reported that websites did not load while stopped and loaded after reconnection |

For tests 05, 06, 07, 08, 09 and 10 the reported kernel packet-drop counter was zero. The final counter for test 11 was not provided. In test 10, disabling captive portal through ADB failed because `WRITE_SECURE_SETTINGS` was unavailable; do not treat system connectivity checks as disabled.

## Classification of observations

- Local ARP/DHCP, IPv6 Neighbor Discovery/Router Solicitation and multicast-group management must be distinguished from user Internet traffic. mDNS/SSDP disclose local metadata but do not by themselves prove a global Internet leak.
- Operator IKE/IPsec packets seen in earlier experiments disappeared after VoWiFi/SIM conditions changed. This is evidence of correlation, not proof of attribution for every packet.
- In test 09, requests to typical connectivity-check domains and HTTP `GET /generate_204` are consistent with Android/MIUI Connectivity Checks. Their direct egress was observed, but the originating system UID was not confirmed. These requests can disclose the IP address and connectivity state; they are not equivalent to disclosure of browsing history.
- Tests 07 and 11 exposed DNS names outside the tunnel. In test 11, some were names deliberately selected by the operator. Do not classify all these requests as harmless system checks. The state of system rules at the time, the source of the requests and the exact root cause require further investigation.
- Direct application requests to update APIs and bootstrap services require separate review; they must not be silently excluded from privacy criteria.

Reference material on similar platform limitations: [Mullvad — DNS traffic can leak outside the VPN tunnel on Android](https://mullvad.net/en/blog/dns-traffic-can-leak-outside-the-vpn-tunnel-on-android), [Mullvad — Known issues](https://github.com/mullvad/mullvadvpn-app/blob/main/docs/known-issues.md). Similarity does not establish the cause on this specific firmware.

## Residual test matrix

| Property | Status |
|---|---|
| IPv4 TCP and ordinary DNS during normal QUIC | PASS in the tested scenario |
| Automatic failover/failback | PASS in the tested scenario |
| Full outage and subsequent recovery | Recovery PASS; direct system checks in test 09, no other Internet records observed in repeated test 10 |
| IPv6 through the tunnel | Functionally confirmed by the operator: IPv6 was available with VPN and not detected on home Wi-Fi without VPN |
| IPv6 fail-closed when native IPv6 is available | NOT TESTED; `::/0` and IPv6 TUN are present in source, but this is not physical proof |
| User UDP/DATAGRAM during failures | PARTIAL; ordinary load was observed, but no controlled UDP probes or DATAGRAM-only outage tests |
| Manual stop/start with Lockdown | DNS/TCP FAIL in tests 07/11; the operator reported that website loading was blocked |
| Forced termination of Go/QUIC/HEV and VpnService | NOT TESTED in a controlled physical matrix |
| LTE, Wi-Fi/mobile handover, boot, permission grant/revoke, Always-on/Lockdown variants, total physical offline, captive portal, screen-off | Controlled physical matrix not complete; ordinary use is not a substitute |

## Follow-up

1. **Android Lockdown hardening:** investigate retention of the blocking TUN during manual stop with Lockdown, direct DNS during stop/start, existing connections and direct control requests, including updater traffic. Verify on a physical device and document unavoidable system exceptions. Do not claim the leak is fixed until a repeat capture confirms it.
2. **Expanded physical matrix:** native IPv6 fail-closed with a positive control, controlled UDP/DATAGRAM, LTE and handover, prolonged sleep/Doze, process termination, boot, captive portal and complete physical-network loss.
3. **Build identity:** repeat the relevant tests on a clean, identified RC2 build after version metadata and artifact identity are synchronized. Retain the APK hash and VCS revision with the capture evidence.

This report is evidence about the tested device, firmware, network topology and build only. It must not be generalized into a universal Android no-leak guarantee.
