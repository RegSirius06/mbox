# RC2 APTCP root-Bind micro proof set

This is a new, isolated proof set. It does not modify existing Noise, Bind,
Resume, HTTP, Lean or RC1 files and does not overwrite prior evidence.

## Why this exists

The previous progressive `02_root_bind.spthy` carried Noise internals into
every Bind proof. That model was run with 160 GiB and 32 RTS capabilities and
the VM crashed. This replacement has five rules and ten individually selected
lemmas.

## Trust boundary

`ImportNoiseRootKeyInterface` is an explicit compositional interface. It
creates matching client/server root-key state and emits
`NoiseRootKeyInterfaceAssumed(c,root,rootKey)`.

This model proves the APTCP Bind contract conditional on that interface. It
does not prove Noise key establishment again and does not itself prove that
the imported key is the exact output of `01_noise_export.spthy`. Connecting
the already-proved Noise output to this interface remains a separate
composition/refinement obligation.

The model is deliberately conservative:
- client identity and root SID are public;
- Bind proof messages are visible to the Dolev-Yao network;
- the root key is secret unless `RevealRootKey` fires;
- MAC is an ideal free symbolic constructor;
- APTCP SessionID is fresh;
- client and server pending states are linear, so a logical Bind is one-time.

## Ten obligations

1. Server acceptance requires a client proof or prior root-key disclosure.
2. Client acceptance requires a server proof or prior root-key disclosure.
3. Server acceptance requires the Noise root-key interface.
4. Client acceptance requires the same Noise root-key interface.
5. The root key remains unknown if it is never revealed.
6. The server accepts at most once.
7. The client completes at most once.
8. Client and server proof roles use distinct MAC domains.
9. An honest complete Bind trace exists.
10. The explicit key-reveal path is reachable.

## Run

```bash
python3 tools/check_bind_micro.py
python3 run-bind-micro.py
```

Run one obligation only:

```bash
python3 run-bind-micro.py --only server_bind_origin_or_reveal
```

Defaults: one process at a time, 8 GiB memory maximum, swap disabled,
4 RTS capabilities, 180 seconds per lemma. Hard upper bounds are 16 GiB
and 8 capabilities.

Results are written under:

`~/mbox-rc2-formal/results/logs/rc2-bind-micro-v1/`

A `VERIFIED` result proves only the stated conditional symbolic Bind property.
It is not a full RC2 implementation-refinement theorem.
