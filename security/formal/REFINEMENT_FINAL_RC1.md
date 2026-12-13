> **Historical record — not an RC2 runbook.** This page preserves the design, commands and evidence from the named beta/RC1 period. For current operation use the [MBox RC2 documentation](../../docs/README.md) and [RC2 acceptance status](../../docs/STATUS.md).

# RC.1 — final scoped source refinement argument (v1.3)



Reviewed base: `6b96b851e6ce5051fab7d3ee58e63048cc2bfd05`.
The preceding `REFINEMENT_RC1.md` remains the record of R1–R6. The operator
reported `TestMBD3RefinementActivationProjection` PASS in 20 repetitions with
`-race`. This supplement closes the remaining *manual, conditional* arguments
for the security-event projection below. It does not claim machine-checked
trace inclusion of the complete executable or a computational reduction.
No existing Lean or Tamarin formula, evidence or wire encoding is changed.

## A. Key confirmation and the state machine

Fix a matching honest pair of completed Noise sessions. Assume fresh ephemerals,
unique SIDs (up to random collision probability), ideal DH/AEAD/MAC/KDF and
secret derived keys as in the verified Tamarin theory. Runtime key or endpoint
compromise is outside this case. In the following, internal steps that have no
security event or new adversary observation can stutter in the projection.

1. `client/crypto.go:buildOpenRequestWithKeys` builds message one, using the
   exact public ephemeral for a resume proof. `server/crypto.go:serverHandshake`
   authenticates the first message, parses the device/route/root, and derives
   candidate keys. `server/http_handlers.go:handleOpen` may still reject it.
   For a resume, project public `ResumeCandidate` only after
   `findMBD3Resume` and successful `registerSession`, at the attempted reply
   emission; internal key derivation before authorization is not this event.
   A dropped response is an allowed network action. Probes are not logical
   session establishment; their separately generated keys are not reused.
2. `finishClientHandshake` verifies the response and derives keys before
   `openTunnelHTTP` starts uploader/downloader/delivery goroutines. Therefore
   a newly emitted authenticated UP under these keys follows the concrete
   `ClientComplete` or `ClientResumeComplete` event. A successful response
   status by itself cannot create that event.
3. For a fresh root, `server/mbd3.go:run` accepts from its own private APTCP
   server. The physical `frameOpen`/`frameData` paths are reached through
   `handleUp`: control MAC, full AEAD open and ordered counter, unpadding,
   then `parseFrames`. The raw physical stream is tied to this root's pipe.
   `common/mbd3/adapter.go:Bind` checks the client-role HMAC over the APTCP SID
   before responding; `client/mbd3.go:newMBD3Tunnel` sends the corresponding
   client-role proof after its Noise handshake and uses the same root key.
   `markMBD3Bound` then checks that the root is still registered and live.
   Project `ServerAccept` at this bound transition, not at `registerSession`.
   The one `run` worker calls this binding path once for the root; failure
   stops the root. Replacement of another same-identity root is after binding.
4. For a resume, `findMBD3Resume` checks root binding, lifecycle and the full
   identity/route/upstream tuple, including PSK hash, and authenticates the
   new ephemeral with the root control key. Registration rechecks that the
   same root is registered, live and bound. A candidate alone cannot replace
   the active carrier. The physical `frameOpen` under the new UP key is the
   key-confirmation evidence; the real path checks MAC and AEAD before parsing.
   Project `ResumeActivated` on the first strict generation increase in
   `activateMBD3Carrier`, under `sessionsMu`, as established in R4.
   Because that generation is never assigned again in this live root and the
   registry rejects stale pointers, subsequent successes for the same
   generation do not emit another abstract activation. `closeSession` removes
   the registration without resetting the generation; `stop` removes the root.

Hence, conditional on the cryptographic and ownership assumptions, every
projected initial acceptance or resume promotion has a preceding authenticated
key confirmation, and a matching honest session has a preceding client
completion. Copying an old OPEN can create a candidate but cannot authenticate
new UP records under the fresh responder key. The abstract confirmation is a
projection of evidence, not a literal packet in the Go wire format. The
stronger initial bind and the additional server authorization checks are
compatible with this projection; they reject extra executions rather than
adding unauthenticated acceptance. `close`, revocation and expiry can remove
state, and can cause loss of progress; no availability or atomic recovery
claim follows. In particular promotion precedes successful pipe dial/stream
admission. The existing logical PING after recovery is a health check, not
part of the Tamarin acceptance event.

Evidence: `TestMBD3ResumeWireBindingAndReplay`,
`TestMBD3ResumeAuthorizationAndGeneration`,
`TestMBD3RefinementActivationProjection` (reported PASS), and the new
`TestMBD3RefinementAuthenticatedPromotion`. The latter runs the real HTTP UP
handler with synthetic pre-authorized candidate keys and a deliberately closed
pipe: invalid MAC, copied valid MAC with altered ciphertext, valid confirmation,
then replay. It checks the registry and accepted record counter. It does not
replace the existing real-Noise handshake/recovery E2E tests.

## B. Composition at the tunnel security boundary

Let q denote a physical session and d a direction. The reliable key scope is
(q,d,reliable); the datagram key scope is (q,d,datagram,epoch). The control
key and datagram attach/accept proofs have distinct derivation scopes. The
real `NoisePrologue`, `split`, `ControlSecret`, `controlmeta.Derive`,
`DatagramSecret` and `NewRecordEpoch` match these roles, under the stated
ideal key-separation and correct-primitive assumptions. In particular the
relay's outer `origin_hmac_secret` is not a key in any of these scopes.
The symbolic model uses ideal names and functions; no claim that finite byte
strings are injective cryptographic terms or independent in a computational
sense without a PRF assumption is made.

Let a fresh, otherwise unknown symbolic payload enter the trusted tunnel.
Consider its first deduction by the hostile relay. On the audited data-plane
paths, before the public HTTP or QUIC boundary, it can only be in a protected
record or a derived observation (size/timing etc.). For the symbolic payload
claim, those observations do not disclose the atom. The reliable path uses
`uploader -> sealUp -> request` and `prepareDownResponse -> sealDown ->
writeCachedResponse`; the datagram path uses `Lane.Run -> Record.Seal ->
WritePacket`. The receiver paths authenticate all chunks or the datagram
before frame dispatch. The HTTP envelope is an encoding, not an additional
cryptographic assumption. `relay/main.go` forwards outer bodies and signs
outer requests; its possession of that HMAC secret gives no permission to
forge inner control or record authentication. A genuine cached record is a
retransmission, not another seal.

The local Android path is conditional on the actual patched HEV binary,
trusted kernel/SELinux/UID and correct app-private path; ordinary foreign
UIDs do not own either pipe endpoint or pass both peer-UID checks. The Origin
per-root APTCP server uses `StartListener(PipeListener)`, and its session map
belongs to that server instance. `NewClientWithDial` uses the private bridge;
`ptcp_go.Client.dial` returns via the custom transport branch rather than
falling back to TCP. The root-bound bridge carries APTCP bytes within the
outer authenticated stream; `server/mbd3.go:run` admits mux traffic only after
binding. Logical APTCP state is reused only with an authorized carrier in that
root. This is a byte provenance argument (chunking, coalescing, buffering and
retransmission need not preserve message boundaries). It depends on correctness
of the pinned library, no unexpected local plaintext path, and trusted endpoint
execution, not on independent encryption by APTCP. The Origin/sing-box path
is explicitly trusted, including its loopback UDP association.

Under these conditions the first deduction of an otherwise unknown payload
in the ideal abstraction requires exposure of a corresponding traffic key or
access to a plaintext endpoint, as in the verified local-relay contract.
Conversely, an authenticated record without key exposure originates from the
matching sender; replay is dealt with at the record layer (R3 and C below).
This composes the prior key-secrecy and record-provenance arguments at the
specified boundary *conditionally*. It does not establish a machine-checked
combined Tamarin theory, a whole-program noninterference theorem, TCP exactly
once semantics, secrecy of attacker-known messages, or a computational
indistinguishability bound. An app can intentionally send data to an attacker.
Traffic analysis, external DNS/egress, availability, logs, OS compromise and
malicious installed endpoint code are outside this conclusion. Trusted
provisioning is essential: a hostile relay must never receive profile PSKs or
terminate TLS for plaintext secret subscription responses. Actual deployment
and APK/native artifact inspection remain acceptance gates, not inferred facts.

## C. Concurrent UDP/stream ownership and replay invariants

In `client/datagram_lane.go`, `datagramRunning` admits one worker under
`datagramMu`; attempts monotonically consume the next epoch before dialing.
At the Origin `serveOriginDatagram` verifies the attach HMAC before taking
`s.mu` and committing a strictly higher epoch. It rechecks the epoch and
closed state before publishing the lane. Creating an unused Record context
before this check does not emit a ciphertext. A delayed attach response cannot
publish a lower epoch; `CompareAndSwap(lane,nil)` cannot clear a successor.
`Lane.Run` owns its tx/rx contexts and `Record.Seal`/`Record.Open` serialize
nonce/window state under their mutex. Given separated keys and one sender
per scope, the counter is consumed once and capped (2^24); retrying an attach
consumes a fresh epoch rather than resetting a counter in the same scope.

For the receiver, define H=high and S={n : n is represented in seen at H}.
Inductively an accepted n cannot be accepted again: if n remains in the
64-entry window it is marked, and if it falls below the window it is rejected
by the age test. An unsuccessful authentication leaves (H,S) unchanged.
A large advance discards old marks but makes those numbers permanently too
old. Thus at-most-once acceptance of a specific record identity (q,d,epoch,n)
is preserved under serialized concurrent calls, not at-most-once delivery of
an application UDP payload across multiple scopes. Reliable UP/DOWN remain
as R2/R3; their ciphertext replay identity includes the carrier SID and
counter. Key budgets are engineering limits, not numerical GCM security bounds.

The logical root and carrier pointers scope all UDP dispatch:
`activeMBD3UDPLogical` checks the registered active carrier under `sessionsMu`;
client `handleFrames` checks the logical carrier pointer before recursion;
`onUDPData` checks the destination, flow ID and the selected flow object,
including its closed flag under `enqueueMu`. APTCP recovery changes the
physical carrier, not the logical mux/flow map. `Lane.Offer` transfers
ownership even on a congestion drop; fallback is used only if it returns false.
An in-flight packet that passed a check just before retirement can finish on
its original logical association. There is no strict barrier promising that
no packet from an old epoch completes after handover. This is permitted by
best-effort UDP and does not create a new authenticated record or access to a
different logical root. Do not equate packet delivery with the epoch commit.

One concrete gap found in this review: the shared client `atomic.Uint32`
stream/flow ID counter was incremented with `Add(1)`; after 2^32 allocations
it could wrap to zero and then reuse earlier IDs within the same logical mux.
Rejecting just zero in the UDP branch was insufficient. A delayed legitimate
frame might then refer to a different flow owner. This is a theoretical
long-lifetime correctness/security-invariant issue, not an observed practical
attack. The companion small code change saturates the allocator. Every
successful CAS advances N to N+1, 0<N<=2^32-1. CAS serializes the competing
updates, so all successful results are distinct; at the maximum, every
subsequent allocation returns zero (failure), without modifying N. Both TCP
and UDP reject failure before publishing a new flow. UDP handoff failure now
uses existing `closeLocal` cleanup before deleting the old stream itself.
The logical mux preserves N across carrier changes. A new logical session has
its own namespace; the authenticated physical scope is independently keyed.
A malicious authenticated client can still choose its own IDs, and this
argument concerns the honest MBox allocator, not a global ID history for all
arbitrary peers. New streams fail closed on saturation until a fresh logical
session. No wire field or format changes. The test drives 32 allocations at
an artificially near-exhausted counter and checks uniqueness and saturation.

Existing evidence targets: `TestOriginDatagramReattachWithRekey`,
`TestOriginDatagramDelayedProofCannotReplaceNewerLane`,
`TestOriginDatagramAssociationAndReplay`, `TestMBD3UDPRejectsInactiveCarrier`,
`TestMBD3UDPUsesOnlyCurrentCarrier`, `TestConcurrentGetPostDownCommitIsStrictlyOrdered`,
and the dgram record/budget tests. Physical handover, resource release and
backpressure are dynamic gates. No universal concurrent Go trace proof is
provided. Administrative revocation may race in-flight operations; this
review does not prove instantaneous revocation of an already accepted packet.

## Release decision and remaining gates

These three arguments complete the selected manual refinement review, subject
to the named assumptions and new regression tests. The 45 previously verified
assertions remain exactly as before. No new symbolic proof count is claimed.
The isolated allocator test is not a substitute for executing the entire code.
Until the new tests and actual integrated deployment gates pass, do not claim
release readiness or a fully verified executable. Computational security,
whole-program machine refinement, independent review and availability remain
unproved; these are explicitly outside this scoped RC.1 acceptance argument.

Use the existing suite from a clean detached worktree at the exact reviewed
release-candidate commit; no new test framework is needed:

```bash
PYTHON="$LAB/tools/py-formal/bin/python" FUZZ=1 LONG_TEST=1 \
    bash security/check-linux.sh "$OUT"
(cd third_party/ptcp_go && go test -race -count=1 -timeout=30m ./...)
go test -race -count=20 -run '^TestStreamIDExhaustion$' ./client
go test -race -count=20 -run '^TestMBD3Refinement(AuthenticatedPromotion|ActivationProjection)$' ./server
```

Run the optional other-UID test only on the dedicated lab, using a compiled
test binary, not a privileged general suite. Record exact commit, tool versions,
logs and status; test actual signed Android artifact and private IPC, Always-on
Lockdown, QUIC/HTTPS recovery both ways, UDP, large transfer, and a controlled
TLS-terminating relay with synthetic payload markers and negative record/control
checks. Verify provisioner TLS endpoint, no relay access to PSKs, Origin binding
and firewall, and coordinated old/new wire compatibility before staging. The
current CI or successful tests of isolated fixtures do not establish these gates.
