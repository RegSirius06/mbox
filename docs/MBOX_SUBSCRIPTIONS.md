# Subscriptions — MBox 1.0.0-rc.3


Subscription JSON v2 remains a separate format version from MBD3 and the application release. RC3 requires explicit `transport.egress_id` and authenticated MBD3 OPEN. The source/build metadata caveat above applies to the app/CLI labels, not to the subscription JSON version.


<!-- MBOX-RC1-DOCS -->
> **1.0.0-rc.3 — release candidate (prerelease), not stable.** Android versionCode 17. [Acceptance status](STATUS.md).

[Русский](ru/MBOX_SUBSCRIPTIONS.md) · [Admin](ADMIN.md)

The service returns subscription JSON version 2. Each issued profile has an explicit `transport.egress_id`; the origin validates the requested exit via authenticated MBD3 OPEN. MBD3 is not the subscription API version. Older v1/wire clients are unsupported. One canonical secret HTTPS subscription may contain several profiles. Existing valid token digests and canonical signing/derivation state should be preserved during migration; refresh the subscription after the coordinated upgrade. Do not infer multiple independent origins from multiple exit locations.

Tokens are bearer secrets. Back up the subscription database and `/etc/mbox/subscription-link.key` together with the user database and server keys. Revoking a token prevents further retrieval, but does not by itself revoke credentials already issued; use user revocation/PSK rotation when necessary. Do not publish profile links or tokens.

On the VPS use `bash install.sh --with-subscriptions` for the loopback service and admin. Expose the subscription path only after explicitly validating an appropriate TLS reverse proxy. Example Caddy route (adapt to your existing configuration; never overwrite it):

```caddyfile
handle /mbox/sub/* {
    log_skip
    reverse_proxy 127.0.0.1:18450
}
```

Do not strip the prefix with `handle_path`. Keep token-bearing URLs out of logs and analytics. Validate/reload Caddy separately. Check that an invalid token returns 404. The install command does not restart Origin/QUIC or modify Caddy. See [server setup](SERVER_QUICKSTART.md).

## RC3 and first stable release contract

MBox 1.0.0-rc.3 and 1.0.0 use MBD3 and subscription JSON v2. The embedded profile has its own version. Android sends `X-MBox-Versions: 2` and expects the integer 2 in `version`. No header selects plain v2. An explicit offer without a common version returns HTTP 406. Beta subscription v1 is retired. For a v1 cache, save the URL and confirm the trusted endpoint serves v2. Stop the VPN, remove only that v1 entry and reimport the verified URL. An in-place refresh requires a readable cache for identity checks.

Starting with 1.0.0, test each stable release with every earlier stable release in both directions. Old clients must receive compatible subscriptions from new servers and new clients must read old servers. Unknown optional fields may be ignored. Negotiate mandatory features explicitly. If a client cannot meet an access policy, explain the refusal and keep restrictions enforced. Prereleases are outside this guarantee.

[Quotas and periods](PERIODS.md) · [API compatibility](COMPATIBILITY.md)
