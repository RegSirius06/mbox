# Development guide

[Handbook](README.md) · [Build Android](../android/README.md) · [Contribute](../CONTRIBUTING.md)

| Directory | Contents |
|---|---|
| android/app | UI, profile import and VPN service |
| client and common | Client core and shared components |
| server | Origin, accounting and access policies |
| tools | mboxctl, admin panel and subscription issuer |
| relay and deploy | FastCGI and installation resources |
| security | Models, verification scripts and results |

Start with a focused change and a test. Identify affected components, compatibility, commands and observed results in the pull request. Discuss format changes first. Use private reporting for security issues.

The root LICENSE contains GNU AGPLv3. Review component licenses, notices and source obligations for distribution or network use of modified software. Maintain your own keys, branding, updates and fork compatibility. Never distribute personal bearer tokens in a shared APK.
