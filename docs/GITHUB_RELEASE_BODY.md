# MBox v1.0.1 · draft

Android 10+ ARM64, `io.mbox.android`, versionCode 19. MBD3 and subscription v2 remain in use.

- Android retries session opening with backoff after HTTP 503 and shows the status in connection history. AUTO can try a second authenticated path after an HTTP 5xx response. Account and traffic restrictions remain enforced.
- New connections wait for a usable network during suspension. On return of the same network, Android asks the live core to check the session. Stop allows up to two seconds for shutdown.
- Origin sizes new session buffers within the shared budget. DOWN delivery no longer charges queued bytes twice. A live session remains available until its replacement is confirmed. The panel counts active logical connections.
- Under load the gateway and Origin protect slots for opening and closing sessions. Restarting Origin via mboxctl restores previously active QUIC gateways. New counters show pressure and admission failures.
- The client and Origin flush queued TCP data before closing a stream. REG.RU idle rotation waits for the FastCGI response to finish. Relay settings can be changed in the panel or CLI without restarting Origin.

## Before publication

The signed APK, in-place upgrade from v1.0.0 and recovery after a call on Samsung have not been verified. Compatibility, CPU, battery and throughput checks remain pending. Earlier Android 13 testing showed direct DNS traffic during force-stop. Full REG.RU rotation can still interrupt HTTPS. Check Origin configuration, backup and rollback before upgrading. Verify the signing certificate and final APK SHA-256.

- APK · PENDING_SIGNED_APK · PENDING_SIGNED_APK_SHA256
- Git SHA · PENDING_RELEASE_COMMIT
- SHA-256 · PENDING_SIGNER_CERT_SHA256
