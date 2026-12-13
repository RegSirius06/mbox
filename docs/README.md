# Documentation — MBox 1.0.0-rc.2
<!-- Document lineage: this RC2 page supersedes the corresponding 1.0.0-rc.2 candidate documentation. -->

[Русский](ru/README.md) · [Project home](../README.md) · [Release notes](../RELEASE_NOTES.md)


This index distinguishes current RC2 operational guidance from historical beta/RC1 research. All current operator, release and security guides are maintained as paired English/Russian pages. Historical beta/RC1 records remain in their original language where translating them would alter or duplicate the original evidence; they are not current RC2 runbooks.

## Current RC2 guides

| Topic | English | Русский |
|---|---|---|
| Android user guide | [Getting started](GETTING_STARTED.md) | [Начало работы](ru/GETTING_STARTED.md) |
| Origin installation | [Server quickstart](SERVER_QUICKSTART.md) | [Установка сервера](ru/SERVER_QUICKSTART.md) |
| Origin operations | [Operations handbook](ORIGIN_OPERATIONS.md) | [Эксплуатация Origin](ru/ORIGIN_OPERATIONS.md) |
| Web administration | [Admin panel](ADMIN.md) | [Панель администратора](ru/ADMIN.md) |
| Architecture | [Architecture](ARCHITECTURE.md) | [Архитектура](ru/ARCHITECTURE.md) |
| Security boundaries | [Security](SECURITY.md) | [Безопасность](ru/SECURITY.md) |
| Tests and evidence | [Testing](TESTING.md) | [Тестирование](ru/TESTING.md) |
| Release status | [RC2 acceptance](STATUS.md) | [Состояние RC2](ru/STATUS.md) |
| Installer evidence | [Origin install acceptance](RC2_ORIGIN_INSTALL_ACCEPTANCE.md) | [Приёмка установки Origin](ru/RC2_ORIGIN_INSTALL_ACCEPTANCE.md) |
| Physical audit | [Android leak audit](RC2_PHYSICAL_LEAK_AUDIT.md) | [Физический аудит Android](ru/RC2_PHYSICAL_LEAK_AUDIT.md) |
| RC2 implementation | [Acceptance record](RC2_ACCEPTANCE.md) | [Запись о реализации](ru/RC2_ACCEPTANCE.md) |

## Operator references

- [CLI reference](MBOXCTL_REFERENCE.md)
- [Subscriptions](MBOX_SUBSCRIPTIONS.md)
- [Network compatibility](NETWORK_COMPATIBILITY.md)
- [Network diagnostics](NETWORK_DIAGNOSTICS.md)
- [Noise protocol background](NOISE.md)
- [UDP transport](UDP.md)
- [QUIC DATAGRAM design](QUIC_DATAGRAM_DESIGN.md)
- [TLS rotation](QUIC_TLS_ROTATION.md)
- [Tools reference](TOOLS_REFERENCE.md)
- [REG.RU shared hosting](REG_RU_SHARED_HOSTING.md)

Operational documents that depend on a provider, certificate, deployed relay or server configuration must be checked against the actual deployment before use.

## Security research

- [RC2 security overview](../security/README.md)
- [RC2 formal research index](../security/rc2/README.md)
- [Human-readable theorem catalogue](../security/rc2/THEOREMS.md)
- [Formal architecture boundary](../security/rc2/ARCHITECTURE.md)
- [Machine evidence v3.3](../security/rc2/evidence/v3.3/)
- [Conditional composition](../security/rc2/composition/README.md)

## Historical material

Files explicitly named `BETA*`, `RC1_*`, or dated as an earlier audit are retained as historical evidence. They may describe obsolete commands, release identities or acceptance results. Use the current guides above for RC2 operations. In particular:
- `docs/archive/` contains preserved release-era notes;
- `docs/release-issues/` contains issue-specific tracking material;
- `docs/RC1_*` and `security/formal/*RC1*` describe the RC1 migration or research baseline.

Historical content is not deleted merely because a newer release exists; its original version context is part of the evidence.
