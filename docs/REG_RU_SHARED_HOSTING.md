# REG.RU shared-hosting frontend — MBox v1.0.0-rc.2

<!-- Document lineage: this RC2 page supersedes the corresponding 1.0.0-rc.2 candidate documentation. -->

[Русская версия](ru/REG_RU_SHARED_HOSTING.md) · [RC2 architecture](ARCHITECTURE.md) · [RC2 acceptance status](STATUS.md)

> **RC2 scope:** REG.RU shared hosting/FastCGI is an optional HTTPS ingress, not an Origin or egress. The provider controls CPU/process quotas. The RC2 Origin installation lab did not test a remote REG.RU deployment, and the project has not established a universally safe worker/concurrency level.

## Current RC2 integration

FastCGI remains an optional HTTPS ingress and uses the MBD3 relay path. Remote REG.RU deployment, provider quota headroom and live traffic through a production shared-host account are outside the recorded RC2 acceptance. Keep worker rotation disabled unless separately validated. Do not infer remote deployment acceptance from a local relay build or self-check.

## Historical provider and network observations

The plan-selection, domain-category, mobile allow-list and beta-era measurements below were collected during earlier test periods. They are retained as hypotheses and historical observations, not as current RC2 acceptance evidence. Re-check the provider's current contract, support policy, plan limits and actual account before deployment.

> **Historical beta.4.4 risk note:** shared-host FastCGI CPU/worker exhaustion was identified as a high-priority operational risk. The frontend uses a provider CPU/process budget not controlled by MBox. Aggressive HTTPS polling, idle workers and parallel users can cause throttling or termination; safe concurrency was not measured or guaranteed. Relay self-check validates the binary, not CPU safety. QUIC DATAGRAM bypasses FastCGI and does not solve HTTPS frontend load. Never include credentials or full subscription URLs in issue reports.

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

Deploy the RC2 relay bundle through the **secure SSH** workflow described in
[`SAFE_SSH_RELAY_DEPLOY.md`](SAFE_SSH_RELAY_DEPLOY.md). It requires explicit
`--remote-private-dir`, `--origin-config` and `--relay-binary` inputs, and
supports `--dry-run` and `relay rollback`. It never silently uses the old
binary template or generates a fresh HMAC key. It also checks HTTP health
and rolls back on failure.

FTPS deployment is **disabled for HMAC-protected relay bundles**, because a shared-host
FTP jail often cannot access an HMAC-key directory outside the webroot.
Normal deployment preserves existing website pages and `.htaccess`; use
`--site` only to intentionally replace the optional decoy pages.

## Verify the frontend

```bash
sudo mboxctl relay test
```

An unauthenticated transport probe normally receives an ordinary 404. For operator diagnosis use `tools/mbox-netprobe` and the stage diagnostics rather than interpreting one browser error as proof of the failure layer.

## Historical white-list qualification (2026-11-05)

On 2026-11-05 a single Android device running the updated beta.2.2 code (now beta.3) connected via this unchanged REG.RU FastCGI frontend to the RU VPS under active mobile allow-list restrictions; Telegram and web traffic worked. Carrier was not identified. This does not establish cross-carrier compatibility, future availability, or leak-free behavior. Published beta.2.1 APK is incompatible with strict origin `cmac`.

## Provider references checked for this guide

- REG.RU shared hosting / FAQ: https://reg-panel.reg.ru/hosting/shared
- REG.RU plan-selection guide: https://help.reg.ru/support/hosting/zakaz-hostinga-rabota-s-uslugoy/sovety-po-vyboru-tarifa-hostinga
- REG.RU identity procedure: https://help.reg.ru/support/pravovyye-voprosy/personalnyye-dannyye/protsedura-identifikatsii-personalnykh-dannykh

Provider plans and terms change; re-check them before deployment.


### FastCGI worker recycling after deployment

A successful relay upload replaces the executable on disk, but `mod_fcgid` may
keep workers running the old (deleted) ELF. The deploy and rollback scripts now
recycle **only stale relay workers belonging to the SSH account and the exact
configured webroot**, before the HTTP health probe. The new workers start on
the next request. An upload made manually with `scp` does **not** run this step;
use `mboxctl relay deploy` for upgrades. In-flight HTTP requests on recycled
workers may be interrupted; arrange a maintenance window for production.
