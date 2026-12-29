# Changelog

## 1.0.1 · unreleased

- Android retries session opening with backoff after HTTP 503 and shows the status in connection history. Account and traffic restrictions remain enforced.
- New connections wait for a usable network during suspension. On return of the same network, Android asks the live core to check the session. Stop allows up to two seconds for shutdown.
- Origin sizes new session buffers within the shared budget. DOWN delivery no longer charges queued bytes twice. A live session remains available until its replacement is confirmed. The panel counts active logical connections.
- Under load the gateway and Origin protect slots for opening and closing sessions. Restarting Origin via mboxctl restores previously active QUIC gateways. New counters show pressure and admission failures.
- The client and Origin flush queued TCP data before closing a stream. REG.RU idle rotation waits for the FastCGI response to finish. Relay settings can be changed in the panel or CLI without restarting Origin.

## 1.0.0

- QUIC recovery after sleep is faster. Time to the first application response depends on the device and network.
- Configurable periods, decimal GB caps and manual credit balances in the panel and CLI.
- Optional Android subscription and profile fields.
- Traffic statistics onboarding.
- New user and administrator guides and Lean results catalogue.
