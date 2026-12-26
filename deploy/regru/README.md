# REG.RU shared-hosting relay deployment

[Русский](README.ru.md) · [Origin operations](../../docs/ORIGIN_OPERATIONS.md) · [Release status](../../docs/STATUS.md)


The REG.RU/shared-hosting frontend is an optional HTTPS/FastCGI ingress component, separate from the MBox Origin VPS and from the final Internet egress.

```text
client → HTTPS → REG.RU shared host / FastCGI relay → Origin → configured SOCKS5 exit
```

The relay forwards the authenticated MBox records to Origin. It is not the final egress and does not issue client credentials. QUIC ingress is a separate optional path and does not make the shared-host CPU/worker quota unlimited.

`mboxctl relay bundle/deploy` manages the generated relay bundle. The bundle may contain decoy site pages; a normal relay deployment deliberately leaves an existing website untouched. Use an explicit site-deployment option only after reviewing the target webroot and preserving a rollback copy.

Provider-specific FastCGI activation rules are not guessed here. Preserve the currently working mapping and test on an authorized disposable path before changing a live site. Provider terms and CPU/process quotas are outside MBox's control. The earlier installation test did not test a remote REG.RU deployment or prove safe concurrency/CPU headroom.

Never include real SSH credentials, private paths, tokens, subscription URLs or server configuration in this repository.
