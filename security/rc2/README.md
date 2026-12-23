# MBox RC2 formal research

**Current research snapshot:** `v1.0.0-rc.2` · source merge commit `ebbb5a9e6e657f11d6271e8b4d1001dcccb7590c`.

[Русская версия](README.ru.md) · [Theorem statements and proof sketches](THEOREMS.md) · [Architecture boundary](ARCHITECTURE.md) · [Research progress](RESEARCH_NEXT.md) · [Русская версия](RESEARCH_NEXT.ru.md)

## Result

The v3.3 Lean package checks twelve claims against the pinned 17-rule joint Noise/BIND/RESUME source theory:

- 11 universal trace claims;
- 1 existential honest-RESUME reachability claim;
- 34 Lean modules compiled and replayed;
- 2,458 declarations, including 1,294 theorem declarations;
- 77 named axiom-dependency reports;
- 24 regression tests passed;
- only `propext`, `Quot.sound` and `Classical.choice` in the audited dependency reports.

The authoritative compact results are in [evidence/v3.3](evidence/v3.3/). The reproducible package and full source are in [lean-joint-v3.3](lean-joint-v3.3/). The expected verification marker is `MBOX_RC2_LEAN_SOURCE_12_OK`.

## Read in this order

1. [Architecture and model boundary](ARCHITECTURE.md) — what the RC2 implementation contains and what the formal model covers.
2. [Theorems](THEOREMS.md) — textbook-style statements and proof sketches for all twelve claims.
3. [v3.3 verification package](lean-joint-v3.3/README.md) — exact input, toolchain, verification procedure and scope.
4. [Evidence index](evidence/v3.3/) — claims, status, axioms, provenance and hashes.
5. [Conditional composition](composition/README.md) — the additional conditional composition result and its premises.

## Important limits

The results concern the formalized symbolic semantics of the pinned model. They are not a computational cryptographic proof, independent certification, Tamarin verification of all twelve claims, or a machine-checked refinement of the Go/Android implementation. The model revision is recorded as `d560aff`; the final RC2 source snapshot is later. The source-to-code relationship remains a separate review obligation.

The twelve claims do not prove physical leak-freedom, Android Lockdown behaviour on every device, availability, zero-downtime recovery, traffic indistinguishability, SOCKS5 exit security or mesh networking. The physical Android audit recorded specific DNS/TCP observations; see [the audit](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/docs/RC2_PHYSICAL_LEAK_AUDIT.md).

The v3.3 package is immutable evidence. Do not edit files under `lean-joint-v3.3/` or its evidence manifests as part of a documentation update; add explanatory material beside the package instead.
