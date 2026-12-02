# Структура кода

<!-- MBOX-BETA52-DOCS -->
> **1.0.0-beta.5.2 — кандидат prerelease.** Android versionCode 14; для публикации необходимы итоговый подписанный APK и приёмка. [Статус и условия выпуска](BETA52_STATUS.md).

В beta.5.2: `client/mbd3.go`, `mbd3_recovery.go`, `mbd3_paths.go`, `mbd3_udp.go`; `server/mbd3.go`, `mbd3_registry.go`; `common/mbd3`, `common/aptcpbridge`. Android: `Mbd3Carriers`, `ProtocolRecovery`, `Mbd3EventDiagnostics` и существующий `MBoxVpnService`. Временные нативные и Android-замеры ресурсов удалены. Старые описания ниже — карта прежней структуры, не полный список.

[English](../CODE_LAYOUT.md)

`client/main.go` и `server/main.go` — bootstrap, а логика разнесена по `session`, `http_transport`, `uplink/downlink`, `streams`, `camouflage`, `network`, `handshake`, `maintenance` и т.д.

На первом этапе это остаётся один Go package на client/server: физическая модульность без рискованного package/API refactor. CI ограничивает размер исходников, чтобы монолит не вырос обратно.
