![MBox](android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png)

# MBox

[Русский](README.ru.md) · [Download Android](https://github.com/RegSirius06/mbox/releases) · [Install a server](docs/FIRST_SERVER.md) · [Documentation](docs/README.md) · [Security](docs/LEAN.md) · [Android screens](docs/ANDROID_SCREENS.md)

MBox is a self-hosted VPN for Android. Bring a subscription from an administrator you trust or run your own Linux server. The server operator manages accounts, routes and access. Installing the app alone does not give you a connection.

**Source version 1.0.1.** Choose a published APK matching your server. Check the release tag, signing certificate and SHA-256 before installing.

## Start here

| I have… | Next step |
| --- | --- |
| A private subscription link or profile | [Connect your Android phone](docs/FIRST_CONNECTION.md) |
| A Linux VPS and a private SOCKS5 exit | [Set up the server and connect the first device](docs/FIRST_SERVER.md) |
| An existing installation | [Upgrade, check services and recover](docs/INSTALLER.md) |

## What you can do

- **On your phone** — import profiles, refresh subscriptions, choose a connection, review traffic by app and change recovery settings.
- **In the web panel** — manage accounts and devices, set expiry dates and share personal subscription links. Use [mboxctl](docs/MBOXCTL_REFERENCE.md) for diagnostics and advanced operations.
- **On the server** — configure ingress, select SOCKS5 exits and maintain an optional FastCGI relay.

## Where traffic goes

```mermaid
flowchart TD
  A["Android"] --> B["HTTPS / FastCGI"]
  A --> C["QUIC gateway"]
  B --> D["Origin"]
  C --> D
  D --> E["Selected SOCKS5 exit"]
  E --> F["Destination"]
```

The administrator configures the available paths. MBD3 carries the session over a supported path. UDP can use QUIC DATAGRAM or STREAMS. Changing paths may preserve connections, but network outages can interrupt sessions. [Architecture](docs/ARCHITECTURE.md)

**Compatibility.** Origin accepts MBD3 sessions and rejects MBD1 and MBD2 OPEN. The subscription service sends JSON v2. JSON v1 is no longer served. The app release, subscription schema and session protocol have separate version numbers.

## Trust and limitations

[Lean research](docs/LEAN.md) covers a symbolic protocol model. It does not verify the Android or server binaries. Device testing observed direct DNS or TCP traffic in some startup, restart and outage scenarios. Long transport jobs were skipped in a recorded run, and an installation test lacked a working upstream. [Security boundaries](docs/SECURITY.md) · [Test status](docs/STATUS.md)

Keep subscription URLs, profiles, keys and raw logs private. Use the repository’s private security reporting channel for potential vulnerabilities.

## Platforms and participation

Android 10+ on ARM64 and Linux servers are supported targets. Linux and Windows desktop clients are planned. iOS and macOS are outside the current roadmap due to development and testing costs.

[Questions and support](docs/COMMUNITY.md) · [Report a bug](https://github.com/RegSirius06/mbox/issues) · [Contribute](CONTRIBUTING.md) · [Build Android](android/README.md) · [License](LICENSE)

Fork maintainers are responsible for their own builds, keys, updates and compatibility. Review applicable licenses before distribution. Never embed a reusable personal subscription in a shared APK.
