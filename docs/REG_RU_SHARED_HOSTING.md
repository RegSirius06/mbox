<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](BETA52_STATUS.md).

FastCGI remains optional HTTPS ingress; MBD3 uses the same relay protocol. HTTP 500 and CPU/worker quota acceptance remain open. No redeployment is needed for client-only stabilization. Keep worker rotation disabled unless independently validated.

> Earlier examples and observations below belong to their described version; verify against current architecture and actual deployment.

> **1.0.0-beta.5.1 — current context.** The material below is retained as a historical reference, not current compatibility guidance or acceptance evidence. Use [status](BETA51_STATUS.md), [architecture](ARCHITECTURE.md) and [server setup](SERVER_QUICKSTART.md). MBD2 and explicit egress are mandatory; old formats are unsupported. FastCGI HTTP 500 remain unresolved; optional rotation is disabled on the test deployment. Physical leak testing and independent security review are incomplete.

> **beta.4.4 OPEN HIGH-PRIORITY OPERATIONAL RISK — shared-host FastCGI CPU/worker exhaustion.** The frontend uses a provider CPU/process budget not controlled by MBox. Aggressive HTTPS polling, idle workers and parallel users can cause throttling or termination; current resource headroom and safe concurrency are **not measured or guaranteed**. Relay self-check only validates the binary, not CPU safety. QUIC DATAGRAM bypasses FastCGI and does not solve HTTPS frontend load. Do not silently alter a working shared-host deployment; open a reproducible issue with anonymized provider limits, worker count, representative load and timestamps, **never credentials or full subscription URLs**. Confirm provider terms permit the intended use.

<!-- MBOX_BETA43_DOCS10 -->
> **beta.4.3 context:** For beta.4.3 start with [server quickstart](SERVER_QUICKSTART.md) and [installer wizard](BETA4_3_INSTALL_WIZARD.md). The following provider observations include historical beta.4.1 and older context. REG.RU resource CPU metrics are **not currently integrated** with MBox.

# REG.RU shared-hosting frontend guide

<!-- MBOX-BETA4.1-ACTIVE-CONTEXT -->
> **Current beta.4.1 context:** The client checks authenticated Noise session health and can recover QUIC without restarting the VPN; see [current status](BETA4_1_STATUS.md), [transport/camouflage limits](TRAFFIC_CAMOUFLAGE_LIMITS.md), and [test evidence](TESTING.md). Older beta.2/3/4 observations in this document are historical, not proof of current P0 leak safety.

<!-- MBOX-BETA4-CURRENT-DOCS -->
> **Version context:** Earlier beta descriptions below are historical. See [current architecture](ARCHITECTURE.md), [UDP](UDP.md) and [beta.5.1 status](BETA51_STATUS.md) for the current transport and acceptance limits.


[Русская версия](ru/REG_RU_SHARED_HOSTING.md)

## What this project expects

The deployment tested by MBox uses **virtual/shared hosting at REG.RU** as the public HTTPS frontend. The FastCGI relay and ordinary decoy website live there; the MBox origin/server can be a separate VPS in Russia or elsewhere, and the final Internet exit can be another hop again.

```text
Android -> HTTPS -> REG.RU shared hosting/FastCGI -> MBox origin -> sing-box -> exit
```

Do not confuse this with a REG.RU VPS. The value of this topology is the ordinary shared-web-hosting frontend and its network placement.

## Plan selection

REG.RU currently separates Linux shared hosting into speed, economy and VIP groups. For MBox use a normal **speed-class** shared-hosting plan (`Хост-0`, `Хост-1`, `Хост-3` in current REG.RU documentation) rather than the smallest static-page-only economy plan. The reason is not storage: the relay benefits from normal dynamic/FastCGI-capable CPU/I/O headroom and predictable web-host behavior.

REG.RU currently advertises unlimited traffic on shared-hosting plans. Treat that as provider-plan semantics, not as a mathematical/no-policy limit: their contract allows intervention when a nominally unlimited resource creates abnormal load or violates service rules. Unlike many CDN products, the plan is not presented as a simple per-GB egress allowance, but you must still obey current fair-use and acceptable-use rules.

**Provider policy matters.** REG.RU help materials list proxy services among disallowed uses on shared hosting. This repository documents a technically tested frontend topology; it does not grant permission to violate provider terms. Before deployment, verify that your intended use is permitted by the current contract/support policy.

## Identity verification

Hosting customers can be required to complete provider identity verification. Complete it with accurate data. For `.ru/.рф/.su`, Russian rules effective from 2026-09-01 add mandatory administrator identification through ESIA for registration/renewal.

A domain does not have to be registered at REG.RU merely to point at REG.RU shared hosting, but provider/registry identity rules still apply.

## Domain choice and the MegaFon hypothesis

A `.fun` domain has historically worked in the relevant restricted mode on MTS/T2 in this deployment class, while on MegaFon the `.fun` site itself has at times failed in an ordinary browser. That means at least one MegaFon failure mode can occur before MBox.

The next useful test is therefore **not** to change Noise or invent more obfuscation. Put `.fun` and `.ru` hostnames on the same shared-host backend and compare them. A `.ru` name may be treated differently by an operator allow-list/category system, but that is only a hypothesis until measured.

Keep as much as possible identical:

- same shared-host account/webroot/backend;
- same relay;
- same origin;
- same MBox paths;
- same phone/APN/time window;
- valid certificates for both hostnames.

Then run the matrix in [`OPERATOR_TEST.md`](OPERATOR_TEST.md).

## Deploy the relay

Generate the bundle on the MBox admin/origin host:

```bash
sudo mboxctl relay bundle
sudo mboxctl relay paths
```

Deploy RC1 through the **secure SSH** workflow described in
[`SAFE_SSH_RELAY_DEPLOY.md`](SAFE_SSH_RELAY_DEPLOY.md). It requires explicit
`--remote-private-dir`, `--origin-config` and `--relay-binary` inputs, and
supports `--dry-run` and `relay rollback`. It never silently uses the old
binary template or generates a fresh HMAC key. It also checks HTTP health
and rolls back on failure.

FTPS deployment is **disabled for HMAC-protected RC1**, because a shared-host
FTP jail often cannot access an HMAC-key directory outside the webroot.
Normal deployment preserves existing website pages and `.htaccess`; use
`--site` only to intentionally replace the optional decoy pages.

## Verify the frontend

```bash
sudo mboxctl relay test
```

An unauthenticated transport probe normally receives an ordinary 404. For operator diagnosis use `tools/mbox-netprobe` and the stage diagnostics rather than interpreting one browser error as proof of the failure layer.

## Current white-list qualification

On 2026-11-05 a single Android device running the updated beta.2.2 code (now beta.3) connected via this unchanged REG.RU FastCGI frontend to the RU VPS under active mobile allow-list restrictions; Telegram and web traffic worked. Carrier was not identified. This does not establish cross-carrier compatibility, future availability, or leak-free behavior. Published beta.2.1 APK is incompatible with strict origin `cmac`.

## Provider references checked for this guide

- REG.RU shared hosting / FAQ: https://reg-panel.reg.ru/hosting/shared
- REG.RU plan-selection guide: https://help.reg.ru/support/hosting/zakaz-hostinga-rabota-s-uslugoy/sovety-po-vyboru-tarifa-hostinga
- REG.RU identity procedure: https://help.reg.ru/support/pravovyye-voprosy/personalnyye-dannyye/protsedura-identifikatsii-personalnykh-dannykh

Provider plans and terms change; re-check them before deployment.


<!-- MBOX-RELAY-RECYCLE-2026-11 -->
### FastCGI worker recycling after deployment

A successful relay upload replaces the executable on disk, but `mod_fcgid` may
keep workers running the old (deleted) ELF. The deploy and rollback scripts now
recycle **only stale relay workers belonging to the SSH account and the exact
configured webroot**, before the HTTP health probe. The new workers start on
the next request. An upload made manually with `scp` does **not** run this step;
use `mboxctl relay deploy` for upgrades. In-flight HTTP requests on recycled
workers may be interrupted; arrange a maintenance window for production.
