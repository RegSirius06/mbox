# MBox RC2 Noise → ControlKey bridge v1

Frozen implementation revision: `d560aff996567faafc68569a97faaae097cbe711`.

This package adds the missing formal bridge between the verified RC1 Noise
symbolic key schedule and RC2's actual ControlSecret / controlmeta.Derive /
MBD3 Bind / ResumeProof / HTTP control MAC scopes.

## Critical key-scope correction

The earlier `rc2-shared-root-v1` model proved a valid *single ideal shared-key
MAC contract*, but it is not an exact model of all RC2 carriers. The actual
code has these scopes:

1. Initial Noise session derives `K_root`.
2. The one logical APTCP Bind uses `K_root` and the 16-byte APTCP SessionID.
3. ResumeProof for every new physical carrier uses the OLD `K_root`, bound to
   the 32-byte root session ID and the exact new 32-byte initiator ephemeral.
4. Every resumed Noise handshake independently derives a NEW `K_carrier`.
   Its HTTP UP/DOWN/CLOSE/DETACH metadata uses that carrier's own key.
5. The logical APTCP Bind is not repeated for each resumed physical carrier.
   The logical root remains bound while physical carriers are replaced.

Thus a resumed carrier's HTTP MAC key is not the old root key. This is now
represented explicitly in `03_resume_bridge.spthy` and
`04_http_carrier_scope.spthy`.

## Exact source anchors

- `common/noise/noise.go`: `newSymmetric`, `mixKeyAndHash`, `writeMessage`,
  `ReadMessage`, `split`, `ControlSecret`, `ChannelBinding`.
- `common/wire/noise_record.go`: `NoisePrologue`.
- `common/controlmeta/controlmeta.go`: `Derive`, `tagBytes`, `Tag`, `Verify`.
- `common/mbd3/adapter.go`: `Proof`, `ResumeProof`, `Bind`.
- `client/crypto.go`, `server/crypto.go`: client/server handshake completion,
  control key derivation, root and resume payload parsing.
- `client/mbd3.go`, `server/mbd3.go`: the one-time APTCP Bind.
- `server/mbd3_registry.go`: root-bound check, identity/upstream checks,
  ResumeProof verification, candidate registration.
- `client/uplink.go`, `client/http_transport.go`,
  `server/http_transport.go`, `server/http_handlers.go`: per-session HTTP MAC.

The exact Tamarin symbolic labels correspond to the byte strings as follows:
- `MBOX-NOISE-CONTROL-EXPORT-V1-NUL` = `MBOX-NOISE-CONTROL-EXPORT-V1\0`
- `MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL` = `MBOX-HTTP-CONTROL-V2\0KEY\0`
- `MBOX/MBD3/LOCAL-BINDING/v1-NUL` = `MBOX/MBD3/LOCAL-BINDING/v1\0`
- `MBOX-HTTP-CONTROL-V2-NUL-REQUEST-NUL` = `MBOX-HTTP-CONTROL-V2\0REQUEST\0`
- `MBOX3-NOISE-CTRL2-RESUME2-NUL` = `MBOX3-NOISE-CTRL2-RESUME2\0`

The Bind and ResumeProof message bodies are represented as tuples; the Lean
`RC2MACEncoding.lean` proof establishes injectivity of the exact byte
serialization for fixed 16-byte APTCP SID, 32-byte root SID, 32-byte ephemeral,
and bounded HTTP fields/counters. The symbolic MAC constructor remains an
ideal Dolev–Yao assumption, not a computational theorem about HMAC-SHA256.

## Model order

- `01_noise_export.spthy`: exact symbolic Noise key schedule and exporter.
- `02_root_bind.spthy`: initial root APTCP Bind with role-separated proofs.
- `03_resume_bridge.spthy`: old root-key ResumeProof, identity matching,
  authorized registration, new independent carrier Noise key.
- `04_http_carrier_scope.spthy`: HTTP MAC verification under each physical
  carrier's own control key.

The models are progressively larger. Run one group at a time. Every proof is
invoked separately; a timeout or warning never counts as VERIFIED.

## Explicit non-claims / next bridge

This is not a computational proof of X25519/HKDF/AES-GCM, not a complete
Go trace-refinement proof, and not the full RC2 protocol theorem. The model
abstracts the exact Noise HKDF outputs by free constructors `mix`, `pskhash`,
and `expand`; this captures the protocol dependency graph and ideal key
separation. It does not prove the concrete primitives satisfy those ideal
assumptions.

The model stops at successful RESUME candidate registration and per-carrier
HTTP authentication. HTTP sequence/ACK replay-window semantics are not proved
here; query fields are exposed to the adversary, and this layer proves MAC
origin/authenticity and carrier-key scoping. It does
NOT yet model the physical `frameOpen` UP record,
generation promotion, standby, recovery PING, APTCP stream lifecycle, UDP
epochs, local IPC, relay behavior or mesh. Those remain separate layers.
The server-side identity tuple is abstracted as one stable `ident` fact and is
made public to the adversary (a conservative over-approximation). Root and
carrier session IDs are also public, matching their appearance in HTTP paths; a separate
source-refinement obligation maps it to client/account/device/egress, PSK hash
and upstream checks in `findMBD3Resume`.

The `ServerNoiseHandshakeComplete` event denotes successful server-side
Noise Split and key derivation, not successful response delivery or session
registration. `ServerCandidate` / `ResumeCandidate` denote successful
registration. `ResumeAuthorized` denotes successful `findMBD3Resume` checks.
The root Bind events are separate from physical carrier activation.

## Install into the research lab

```bash
bash install.sh
cd ~/mbox-rc2-formal/noise-control-bridge-v1
python3 tools/check_static.py
```

## Run

```bash
python3 run.py --group noise
python3 run.py --group bind
python3 run.py --group resume
python3 run.py --group http
python3 run.py --group all
```

Each group includes an explicit exists-trace witness so universal properties are not accepted solely on vacuous traces. Agreement/authenticity lemmas include explicit pre-compromise exceptions: a client-side impersonation needs PSK plus responder-static compromise, while a forged client initiation needs PSK compromise; late compromise is treated separately. Default cap: 4 GiB RAM, swap disabled, 2 threads, 90 seconds per selected lemma.
