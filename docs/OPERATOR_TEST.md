# Check DNS after an IP change

[Русский](ru/OPERATOR_TEST.md) · [Plans and domains](REG_RU_SHARED_HOSTING.md)

The tested `.fun` domain became reachable on MegaFon again. A stale DNS record could explain the delay. DNS responses from the outage were not recorded, so the cause remains unconfirmed.

1. Compare the authoritative A and AAAA records with the hosting addresses. Follow any CNAME to its target.
2. Compare results on the same device using mobile data and Wi-Fi. Record the time, TTL and resolver. Android Private DNS and browser secure DNS may use different resolvers from the carrier.
3. If an old address persists, repeat after the previous record's TTL expires. If addresses agree, check the certificate, HTTPS and service availability separately over IPv4 and IPv6.
4. Connect MBox and test actual traffic. Remove addresses, credentials and subscription links before sharing results.
