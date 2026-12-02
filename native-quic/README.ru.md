<!-- MBOX-BETA52-DOCS -->
> **Подготовка 1.0.0-beta.5.2.** Целевая публичная версия: versionCode 14. Текущая частная сборка имеет идентификатор 1.0.0-beta.5.1 (versionCode 13); не публиковать её как 5.2. [Статус и условия выпуска](../docs/ru/BETA52_STATUS.md).

Gateway остаётся физическим QUIC/HTTP3 carrier для обоих протоколов; APTCP логический слой находится в client/Origin, не в QUIC gateway. Клиентский патч №8 не требует отдельного обновления gateway. Проверьте фактическую совместимость и TLS.

**1.0.0-beta.5.1:** отдельный QUIC DATAGRAM переносит UDP по запросу, засыпает и переподключается с новой аутентифицированной эпохой без постоянных PING. TCP/управление продолжают использовать надёжные HTTP/3 streams. См. [DATAGRAM](../docs/ru/BETA44_DATAGRAM_EXPERIMENT.md).

# MBox native QUIC / HTTP3 — 1.0.0-beta.5.1

[English](README.md) · [Android](../docs/ru/GETTING_STARTED.md) · [Ротация TLS](../docs/ru/QUIC_TLS_ROTATION.md)

Модуль native QUIC использует **HTTP/3 через UDP** для существующих аутентифицированных HTTP/Noise-записей MBox. На Android gateway даёт Go core приватный Unix HTTP socket и получает защищённые UDP-сокеты от Android broker. UDP приложений может передаваться отдельным аутентифицированным DATAGRAM или надёжными streams; см. UDP AUTO и диагностические режимы.

- `serve`: дополнительный QUIC listener на VPS, список разрешённых путей и подписанный forwarding к loopback origin. Для деплоя нужно отдельное разрешение администратора; beta.5.1 не требует замены действующего gateway beta.5.
- `client`: защищённый UDP к цифровому IPv4 endpoint из профиля; стандартная проверка TLS 1.3/X.509 цепочки, срока и IP SAN; никаких `InsecureSkipVerify`.
- Успешный QUIC handshake сам по себе **не доказывает** здоровье MBox-сессии. Go core проверяет аутентифицированный Noise ping/pong. Auto может перейти на Cronet HTTPS с обрывом существующих прикладных потоков.

```bash
cd native-quic
go vet ./...
go test -race -count=1 ./...
```

Инструкция оператора по CA/leaf, откату и миграции — [здесь](../docs/ru/QUIC_TLS_ROTATION.md). Профилям beta.4 с доверием к старому leaf может понадобиться однократный аутентифицированный реимпорт до истечения сертификата 7 декабря 2026. При выпуске клиентского обновления таймер ротации на VPS автоматически не активировать.
