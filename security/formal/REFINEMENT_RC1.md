> **Historical record — not an RC2 runbook.** This page preserves the design, commands and evidence from the named beta/RC1 period. For current operation use the [MBox RC2 documentation](../../docs/README.md) and [RC2 acceptance status](../../docs/STATUS.md).

# RC.1 — source-level refinement review, part 1



Reviewed code: `f3f21e9aab50a8f892ff08cd7cffec975edafc7c` (tree
`9677cc726d6f7d883fbad03555af388df9b63f6a`). The executable source is unchanged
from `62b0e6d01deeae075240df85e6670ed09ef6f164`. This report is a manual,
conditional argument for selected safety properties, not a machine-checked
trace refinement of Go, Java, native HEV, the OS or all dependencies. No protocol
change is proposed. The companion regression test must be run on the lab checkout.

## Assumptions and mapping

The existing Tamarin theories and Lean statements remain unchanged. Let C be
concrete executions, T the handshake theory, and L the post-handshake contract.
Full refinement would require an observation-preserving mapping of C into a
composition of T and L, not merely a correspondence of function names. The
following arguments establish narrower obligations under the existing ideal
cryptographic assumptions (including separation of derived keys), trusted
provisioning, trusted Android kernel/SELinux/MBox UID, trusted dedicated Origin,
and fresh independently generated ephemeral keys and SIDs. For concrete random
identifiers, freshness is probabilistic; the registry rejects live collisions,
not every historical collision. No computational reduction is established.

| Abstract event | Concrete event and guard |
|---|---|
| `ClientOpen`, `ClientResumeOpen` | `client/crypto.go:buildOpenRequestWithKeys`, completed first Noise message. Resume proof uses the actual new ephemeral public bytes. |
| `ServerCandidate` | `server/crypto.go:serverHandshake`, successful response creation, not successful delivery of the response or root binding. `server/http_handlers.go:handleOpen` can still reject the candidate. |
| `ClientComplete`, `ClientResumeComplete` | `client/crypto.go:finishClientHandshake`, after authenticated reply, split, version/SID validation and control derivation; `client/session.go:openTunnelHTTP` starts transport workers only afterward. Probe handshakes are not bound logical roots (`client/mbd3_paths.go:probe`, `handleOpen`). |
| `ServerAccept` | `server/mbd3.go:run`: successful `mbd3.Bind` followed by successful `markMBD3Bound`. Initial registration is not this event. |
| `ResumeAuthorized` | `server/mbd3_registry.go:findMBD3Resume`, successful bound-root and identity/HMAC checks; later registration may fail. |
| `ResumeActivated` | First authenticated promotion of a resume candidate to its generation, under `sessionsMu`, in `activateMBD3Carrier`, called by physical `frameOpen` handling. Not every helper return, and not a claim that the APTCP stream or logical health check succeeded. |
| `Sealed`, `Opened` | Authenticated records, with scope (session, direction, record counter). A bundle is a sequence of AEAD chunks, not the literal symbolic ciphertext. Model record acceptance is distinct from application delivery. |
| `HEVSubmitted`, `HEVReceived` | Byte provenance on the private same-UID socket, not one HEV write per Noise record. APTCP/mux/HEV buffering and splitting require a separate composition argument. |

## R1. Handshake/key schedule (source correspondence)

`common/noise/noise.go:newSymmetric`, `writeMessage`, `ReadMessage`, `split`:
initialize transcript with protocol, prologue and responder public key; mix
PSK via MixKeyAndHash, first ephemeral, es, then second ephemeral and ee;
AEAD authenticates the current transcript and encrypted payload updates it.
The responder returns (send=c2, recv=c1), initiator (send=c1, recv=c2).
`serverHandshake` assigns (up=recv, down=send); `finishClientHandshake`
assigns (up=send, down=recv). `ControlSecret` requires step 2 and HMACs the
final chaining key using the dedicated exporter label; `controlmeta.Derive`
uses the final transcript and SID with V2 label. `NoisePrologue` is identical
on both sides and rejects legacy peers at authenticated OPEN. This matches
the *structure* of T's ideal key schedule; it is not an injective map from all
concrete byte strings into ideal terms. Independent fixed-vector tests are
`TestPinnedNoisePublicVector`, `TestControlV2AndResumeVector`, and
`TestMixedProloguesRejected`. They are evidence, not proofs of PRF security.

## R2. Reliable nonce invariant (manual proof)

For one newly allocated directional sender state define N as `upNonce` or
`downNonce`. The mutex in `client/crypto.go:sealUp` or
`server/crypto.go:sealDown` covers reading N, sealing and committing next N.
`common/wire/noise_record.go:SplitNoisePlaintext` bounds each chunk by
65535-16 bytes and count by MaxNoiseChunks; its errors occur before any Seal.
`SealNoiseRecord` checks r <= B and N <= B-r, B=2^20, before the loop.
For the standard AES-GCM CipherState (16-byte tag), each loop iteration
passes `CipherState.Seal`'s only ordinary error checks: N+i < B and length
plus tag <= 65535. Therefore no ordinary returned error after the first
successful Seal can cause a rollback of the nonce reservation. An unexpected
panic/process failure is outside normal continuing execution; a restart must
establish fresh keys, not restore old counters. No concurrent caller may use
another mutable sender counter with the same key.

Base N=0; each successful call emits exactly [N,N+r) and sets N'=N+r.
Since r>=1 and N+r<=B, the intervals are pairwise disjoint and bounded. On a
preflight error N is unchanged and no Seal ran. The counter rollback in the
caller is safe under the above preflight conditions. The uploader seals outside
its retry loop (`client/uplink.go:uploader`); retry uses the same record bytes.
The server serializes down response commits and returns copied cached ciphertext
for repeated request sequences (`server/http_transport.go:prepareDownResponse`).
These are stuttering operations for nonce allocation. A DOWN error after a
successful Seal does not undo the committed nonce. This discharges the local
arithmetic/serialization argument behind `reachable_nonce_unique` for these
reviewed call paths, conditional on single ownership and fresh keys; it is not
an exhaustive whole-program alias analysis. The direct `CipherState.Seal` API
itself is not a nonce allocator.

## R3. Reliable replay and record provenance

`server/http_handlers.go:handleUp` checks control MAC, then serializes with
`upProcessMu`. Cache hit requires hash equality and does not invoke `parseFrames`.
Otherwise `cryptoState.openUp` first authenticates the complete record and
requires counter = lastUpCounter+1 under its mutex. Only afterward is plaintext
unpadded and passed to `parseFrames`. A parse error closes the session; it does
not roll back lastUpCounter. For one live carrier the accepted counter advances
strictly by one. Cache eviction cannot make an old counter acceptable again.
`client/downlink.go:downDeliveryLoop` is a single consumer; authenticated and
unpadded records below nextDown are discarded, a pending counter is stored at
most once, and delivery consumes the next counter. Successful delivery advances
nextDown; failure terminates the worker. Therefore at-most-once processing at
this *outer record* layer, not exactly-once TCP/APTCP/application effects.
`OpenNoiseRecord` checks version/direction, nonzero counter, nonce range, chunk
lengths and complete consumption; all chunks must pass AEAD before plaintext is
returned. AAD includes the full header, chunk index/length and SID. Assuming
AEAD integrity and unique keys/nonces, accepted record chunks have matching
honest origin or a key compromise; copying a genuine record is not a forgery.
The outer HTTP status is not authenticated by Noise; fabricated responses can
cause loss/recovery, not authenticated new user data. Availability is excluded.

## R4. Resume proof and generation uniqueness (manual proof)

`client/crypto.go` computes `ResumeProof` inside the initiator ephemeral callback.
`server/crypto.go` extracts the same 32 wire bytes. `common/mbd3/adapter.go`
MACs the fixed-length root SID and new ephemeral in the distinct resume-v2
scope. `findMBD3Resume` additionally checks root existence, bound/not closed,
detach age, client/account/device/egress, PSK hash and upstream equality.
Replay of a whole authenticated OPEN may create a candidate; it is not fresh
key confirmation. Existing `TestMBD3ResumeWireBindingAndReplay` exercises that
separation with the real OPEN parser and crypto; the test does not execute the
full HTTP activation path.

Fix one live logical root. Let G=`activeGeneration`. `registerSession` increments
`nextGeneration` under `sessionsMu`, checks overflow and live SID collisions,
and assigns the resulting unique generation to the candidate. For the fresh
root it also initializes G; a resume registration does not change G.
`activateMBD3Carrier` rejects a closed/unregistered root, a non-current registry
pointer, and g<G; otherwise it sets G=g, with removal of a displaced carrier.
`noteMBD3DetachLocked` clears activeID only, preserving G, and `closeSession`
removes the detached carrier from the registry. Thus G is nondecreasing. With
unique generation assignment, an accepted equal-generation repeat refers to
that same active candidate; after detach that candidate is no longer registered.
Define the abstract promotion event as the first successful transition g>G
for a resume candidate. It can occur at most once for that generation: after it,
G>=g forever within this root's lifetime. Later calls either stutter with respect
to the projected promotion state or reject. With fresh SIDs, this gives the
uniqueness part of `resume_activation_unique` in the reviewed registry. Initial
root registration is not a resume event. Root destruction ends that lifetime.

There is an important limitation: `server/streams.go:handleFrame` calls activation
before allocation/connection of the physical stream. Hence this event means
promotion following authenticated physical OPEN, not successful stream handoff
or confirmed application recovery. The server may displace a carrier even if
later resource admission/dial fails. The authenticated UP path supplies key
confirmation before frame parsing; the Tamarin abstract `confirm` is not a
literal wire packet. Mapping `ServerAccept` through the APTCP HMAC binding and
mapping all resume confirmations (including concurrent close/revoke) to abstract
client events still needs the call-path/trace composition review. The added
`TestMBD3RefinementActivationProjection` checks the promotion projection against
the real registry functions, including repeated activation, replacement, detach
and stale pointer rejection. It does not prove liveness or all concurrent traces.

## R5. UDP and local isolation (source evidence, remaining obligations)

`common/dgram/record.go:Record.Open` checks replay eligibility and authenticates
before updating high/seen under the same mutex. A receiver rejects all numbers
outside the 64-element backward window or already marked in it. The shift on a
large advance discards old marks; those numbers remain outside the window. This
matches the per-key replay invariant, not global deduplication across carriers.
Client epoch attempts consume a new value under lock (`client/datagram_lane.go`);
Origin verifies attach HMAC and accepts increasing epochs under its lock, then
rechecks epoch before publishing the lane (`server/datagram_lane.go`). Key scope
includes direction, SID, epoch and the separate Noise exporter. Investigate lane
retirement/in-flight callbacks separately: no strict global cross-epoch delivery
cutover follows merely from the per-key replay theorem. No new defect is asserted
without a concrete failing trace.

`client/local_socks.go` requires an owner-only pathname directory, holds a stable
lock and accepts only matching kernel UID; the Android HEV source patch verifies
peer UID before writing SOCKS bytes and rejects IP/DNS fallback and UDP-in-UDP.
`common/aptcpbridge/pipe_listener.go` hands process-local net.Pipe handles through
a channel; client `NewClientWithDial` and server `StartListener` use it instead of
loopback TCP. A normal foreign UID has no address at which to dial this pipe.
These are conditional source arguments, not proof of Android SELinux, the built
AAR, correct deployment or all library call paths. Linux CLI still deliberately
uses TCP SOCKS. Origin-to-sing-box loopback remains inside the agreed trusted
Origin boundary and is not encrypted by MBox. Retain the prior counterexamples.

## R6. REG.RU contract and acceptance gap

`relay/main.go` reads and forwards body bytes and authenticates the *outer*
request with `OriginHMACSecretFile`. A hostile relay knows that outer secret;
it is not a Noise PSK, transport key or control key. No security argument about
inner payload may rely on this outer HMAC. `client/uplink.go` seals before HTTP
request, `server/http_handlers.go` authenticates before parsing, and reverse
DOWN delivery similarly opens before delivering. The reviewed source is
consistent with an untrusted TLS-terminating relay. Check actual deployment to
ensure the relay cannot see provisioning PSKs, subscription payloads, private
Origin keys or debug plaintext. The main and local-relay Tamarin theories are
separate; the abstract fresh payload theorem is not a proof of secrecy of all
application messages, byte-stream composition, traffic analysis or an exit.

## Status and next gate

Manual local arguments: R1 schedule structure, R2 nonce arithmetic, R3 outer
record replay/provenance, R4 generation monotonicity and first promotion uniqueness.
Remaining: whole-program event/observation-preserving composition (especially
key confirmation, UDP lifecycle and byte provenance); artifact/OS and actual
provisioning assumptions; independent code-level review and execution evidence.
The pinned repo has existing tests for crypto vectors, resume, local IPC, UDP,
HTTP replay and full MBD3 recovery. Run the new focused regression first:

```sh
go test -race -count=20 -run '^TestMBD3RefinementActivationProjection$' ./server
```

Then use existing `security/check-linux.sh` (FUZZ=1 LONG_TEST=1), nested ptcp_go
race suite, other-UID IPC tests in the dedicated lab, and real-device gates.
No production deployment. No claim that all refinement obligations are closed.
