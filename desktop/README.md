# MBox Desktop — Linux system VPN lab (1.1.0-alpha.1-dev)

Experimental, not a release or a proven kill switch. Start from the local console of a disposable Arch/Ubuntu VM with a snapshot; do not activate over SSH or on the Proxmox host. Host output is captured; forwarded VM/container traffic, DHCP renewal, suspend, captive portals, competing VPNs/firewalls and boot persistence have not been validated. Physical carriers are IPv4-only in this milestone; inner IPv4/IPv6 are configured, not verified end to end. Do not use for sensitive production traffic yet.

## Design

One systemd target owns the existing Go core, native-quic and HEV. `mbox-net.service` installs an independent nftables output guard and IPv4/IPv6 policy routes through `mboxdev0`. The guard is not tied to the UI or core process. Workers use a dedicated non-login UID; only configured carrier destination IP/protocol/port combinations can leave directly under that UID. DNS uses systemd-resolved on the TUN link. The root-owned setup does not flush existing firewall rules or change main routes. HEV uses the pinned Android private Unix SOCKS patch; it runs with CAP_NET_ADMIN to configure the TUN, which remains a broad privilege requiring review. No protocol/server changes; direct Go HTTPS is not the Android Cronet fingerprint.

The core gets a carrier descriptor and uses the existing authenticated selection/recovery. AUTO includes both candidates; QUIC-only / HTTPS-only include just one. Active is default, passive optional. UDP uses the existing STREAMS lane (QUIC DATAGRAM optimization is not enabled here). The core's existing SIGUSR2 handler receives manual reconnect. There is no separate desktop transport-selection algorithm.

## Build and install

Apply both RC2 base patches (private Unix listener and direct HTTPS candidate) in `develop/rc.2`, run its tests, then merge that branch into `develop/desktop` and apply this overlay. On Arch lab VM: install `base-devel git go python iproute2 nftables systemd sudo curl` using pacman. Run `bash desktop/tools/build-linux.sh "$HOME/mbox-build"` as the ordinary user. It fetches the pinned HEV release/submodules and verifies the two pinned commits and private Unix marker. Review the build and patch before running `sudo bash desktop/tools/install-linux.sh "$HOME/mbox-build"`. This installs root-owned binaries/units and creates a dedicated service UID but does not enable or start networking.

Prerequisites: IPv6 enabled, systemd-resolved active, `/etc/resolv.conf` symlink to `/run/systemd/resolve/stub-resolv.conf`, loose or disabled IPv4 reverse-path filtering. This alpha refuses other resolver arrangements and strict rp_filter rather than changing them automatically. On a disposable VM, record original settings before changing them. Do not activate if another VPN or a conflicting TUN/table/rule is present. The reserved interface/table/priorities are `mboxdev0`, 51872, 10000 and 10001, nft table `inet mbox_desktop_dev`.

## Configuration

Copy a working RC2 runtime JSON, PSK and public key into `/etc/mbox-desktop/` using `sudo install -o root -g mbox-vpn -m 0640`. Set `crypto.psk_file` and `crypto.server_public_key_file` to absolute paths directly in that directory. Set `transport.listen` to e.g. `127.0.0.1:0` (the private Unix socket overrides it), `transport.enable_udp` to `true`, `transport.url` to the canonical real HTTPS URL, preserve valid `client_id`, egress and camouflage fields. Do not share real secrets or paste them in shell history. Keep config directory root-owned and non-writable by the service user. Example `/etc/mbox-desktop/desktop.json` (replace all documentation IPs and domain):

```json
{
  "transport": "auto",
  "active": true,
  "https_ip": "192.0.2.10",
  "quic_remote": "https://192.0.2.20:443",
  "quic_server_name": "quic.example.invalid",
  "dns": ["1.1.1.1", "9.9.9.9"]
}
```

The HTTPS IP must be a correct physical address for the canonical HTTPS URL; TLS verification still uses the canonical hostname. QUIC remote must be a numeric IPv4 endpoint, and the certificate name must match. Optional custom QUIC trust anchor: `/etc/mbox-desktop/quic-ca.pem`, root-owned and readable by mbox-vpn. Never disable TLS verification. The mode may be `auto`, `quic`, or `https`; use `active: false` for passive. HTTPS-only needs only `https_ip`; QUIC-only needs only QUIC fields. Edit settings while disconnected. DNS resolvers will be contacted through the tunnel. A working profile/config is required; subscription import is not implemented.

## CLI/TUI

`mbox` opens the ANSI-themed TUI; `q` and Ctrl+C quit the UI without stopping the system service. `c` starts, `d` then `y` stops, `r` requests the existing core reconnect, `1/2/3` switch pages. `mbox status --json` reports unit status, not proof of authenticated connectivity. `mbox logs` (journal permissions required), `mbox connect`, `mbox disconnect`, `mbox reconnect` and `mbox version` are available. No fixed RGB colors, `NO_COLOR` supported. Profiles/settings pages remain placeholders; full subscription import, ping UI, live setting edits, updater, onboarding and native GUI remain missing. This initial stdlib TUI is not yet a full OpenCode-style Bubble Tea interface.

For initial tests from a local console use `sudo -v` then `mbox connect`. TUI runs unprivileged; start/stop/reconnect use `sudo -n` for exactly fixed systemctl operations. Without a valid sudo timestamp, control requests fail rather than opening a password prompt in raw mode. An administrator may choose a scoped sudoers entry via `visudo` for just these three commands (replace `LABUSER`, do not grant arbitrary systemctl or net.py):

```
LABUSER ALL=(root) NOPASSWD: /usr/bin/systemctl start mbox-desktop.target, /usr/bin/systemctl stop mbox-desktop.target, /usr/bin/systemctl kill --kill-whom=main --signal=USR2 mbox-core.service
```

## Acceptance on disposable VM

1. Record baseline public IP, routing, DNS, interface state and `sudo nft list ruleset`. Ensure local console access.
2. Start `mbox connect`. Inspect `mbox status --json`, `sudo journalctl -u mbox-net -u mbox-core -u mbox-quic -u mbox-hev -b`, `ip -4 rule`, `ip -6 rule`, `ip -4 route show table 51872`, `ip -6 route show table 51872`, `resolvectl status mboxdev0`, `sudo nft list table inet mbox_desktop_dev`. Running systemd units alone do not prove the tunnel works.
3. Test IPv4 and IPv6 egress against a trusted IP-check service, TCP and UDP/DNS; capture physical NIC traffic on the lab VM and verify no direct app traffic or DNS. The only expected transport IP traffic is pinned carrier traffic; local/ARP and other non-IP link protocols are not covered by the output guard. Lack of IPv6 support at the exit may mean no IPv6 connectivity, not a leak.
4. Open TUI, exit with q and Ctrl+C, check core PID `systemctl show mbox-core -p MainPID` and repeat traffic tests. Manual reconnect must not stop guard.
5. Deliberately crash the core (`sudo systemctl kill --kill-whom=main --signal=KILL mbox-core.service`) and separately HEV. Confirm the guard remains and direct traffic cannot leave during recovery, including DNS and IPv6. Capture evidence; test all three modes separately.
6. Explicitly `mbox disconnect`. Verify owned nft table, TUN and policy rules are gone, resolver restored and baseline network works.

If setup fails after the guard is installed, it deliberately leaves the firewall active; use the VM local console. `sudo systemctl stop mbox-desktop.target mbox-core.service mbox-quic.service mbox-hev.service mbox-net.service`, then if state remains `sudo /usr/local/lib/mbox-desktop/net.py down`. On partial cleanup error the guard remains; inspect `/run/mbox-desktop/net-state.json`, owned rules/routes/interface and nft table. Do not blindly flush nftables or routes. A crash between a kernel operation and the state journal write is not yet covered; restore the VM snapshot if necessary. No auto-enable or persistent boot kill switch is provided. Never assume leak freedom until physical capture tests pass.

Local nonprivileged tests: `(cd desktop && go test -race ./... && go vet ./...)`, `(cd desktop/linux && python3 -m unittest -v test_net.py)`. These test command dispatch, palette, key filtering, config parsing, generated firewall and cleanup failure behavior, not actual routing or a remote tunnel.
