> **Historical record — not an RC2 runbook.** This page preserves the design, commands and evidence from the named beta/RC1 period. For current operation use the [MBox RC2 documentation](../docs/README.md) and [RC2 acceptance status](../docs/STATUS.md).

# RC.1 local IPC hardening candidate



Base: `99660389e227c60f277a368313694c6633b45a66`. This changes no Noise,
MBD3 wire encoding, cryptographic derivation, or Lean/Tamarin theory.
Do not release before the Linux/Android integration and real device gates.

## Android boundary

Ordinary apps with a different UID are untrusted; Android kernel, SELinux,
app sandbox and MBox's own UID are trusted. Root/OS compromise, same-UID
code injection, accessibility abuse, shared credentials, and global resource
exhaustion are not addressed by these IPC changes. The application creates
an app-private 0700 directory, passes a pathname AF_UNIX socket to HEV and
Go, and both sides check the kernel peer UID before SOCKS bytes. The socket
is 0600. A stable lock prevents a replacement core from unlinking a live
cooperating core's socket; stale owned socket files are removed under that
lock. No TCP or DNS fallback on Android. HEV UDP-in-TCP is unchanged; UDP-in-UDP
is rejected by the patched Android HEV connector. The TUN/HEV supervisor
remains installed during recovery. Missing socket means no new connection.
Linux CLI still uses its explicitly configured SOCKS TCP listener.

HEV original AAR SHA-256:
`ab6c581e6157680cfe5687ee7bbdcf95405c006c2db3701879ec44b9e5f83836`.
It matches the official release 2.19.3 AAR (609281 bytes), not a guessed
version. Source tag resolves to `c5584feca8f6df70ee53eb2879e034b849a3d15a`,
core submodule `dadbb54bf7509f6dea3c1b30e45198efa400679c`.
`android/tools/build-hev-private.sh` rebuilds from that pinned tree and
submodules using the Android NDK, retaining the upstream JNI class and
packaging only arm64 (the only supported MBox ABI). Record NDK/JDK versions,
source SHAs and AAR digest. The Gradle marker is a configuration guard, not
an authenticity proof; review the source, artifact and build evidence.
The original release used NDK r27d; the script prefers it.

## APTCP

Use upstream v1.1.0 plus an additive dial/listener API only. The original
module sum is `h1:Afxp7J05GN0hbwaTGDEEpFvn8PCU468bG0pSSm6nmj0=`.
The temporary source replacement is stored in `third_party/ptcp_go` to make
this candidate buildable without absolute paths or changes to upstream GitHub.
The minimal upstream diff lives in `third_party/patches`. Remove the source
replacement once a reviewed pinned upstream version exposes the same API.
Both client and Origin use in-process listener handoff via net.Pipe, keeping
APTCP wire, resume and existing MBD3 binding. No addressable endpoint remains
for these links. Full-duplex backpressure, reconnect and large transfers need
integration checks; an unbuffered pipe is not equivalent to TCP buffering.

## Origin and scope of formal claims

Origin, sing-box and administrator are trusted under the revised threat model.
The per-session Origin APTCP listener is also eliminated by the same patch,
without deployment changes. Origin->sing-box TCP/UDP loopback remains a
trusted local path, not cryptographic protection. Use a dedicated managed OS,
restrict service privileges, avoid exposing SOCKS listeners, and audit actual
configuration separately. A remote attacker can still attempt resource
exhaustion; no availability proof is claimed. The existing model covers
network handshake/resume/record properties conditionally, not application
memory, OS security, full concurrent implementation equivalence or egress.
Retain all existing local-read counterexamples and formal evidence.

## Acceptance

Go race tests: private SOCKS same UID, private directory/socket permissions,
unsafe path rejection, concurrent bind/recovery, APTCP bridge. The optional
root-only test exercises a different unprivileged UID and separately exposes
an isolated temporary socket to prove the peer UID check rejects it. Never
run privileged tests on production. Full MBox Go/Python, upstream race, MBD3
HTTP/gateway/UDP, large traffic and real Android Always-on/Lockdown gates
are mandatory before claiming readiness. Test no socket / restart, new TCP
and HEV UDP-in-TCP, AUTO QUIC->HTTPS and HTTPS->QUIC; verify Android test
app under another UID cannot bind/connect to the private path, and that no
MBox SOCKS listener is exposed on TCP. A signed original-package diagnostics
APK is needed for updater acceptance; a lab package deliberately hides it.
