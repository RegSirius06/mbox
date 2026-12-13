# MBox native QUIC / HTTP3 — транспортный компонент RC2

[English](README.md) · [Android](../android/README.ru.md) · [Архитектура](../docs/ru/ARCHITECTURE.md) · [UDP](../docs/ru/UDP.md)


Модуль native QUIC предоставляет HTTP/3 поверх UDP для аутентифицированных записей MBox. Это внешний физический carrier, а не владелец логической сессии MBD3. Логическая APTCP-сессия и решения восстановления принадлежат слою MBD3 клиента/Origin.

## Роли во время работы

- `serve`: необязательный QUIC listener на VPS со списком разрешённых путей и аутентифицированной передачей на настроенный Origin endpoint. Деплой и доверие TLS контролирует администратор.
- Android gateway: предоставляет локальному Go core приватный Unix HTTP socket и получает защищённые исходящие UDP-сокеты через сетевой слой Android.
- Client core: проверяет аутентифицированную liveness MBD3/Noise. Успешный QUIC handshake сам по себе не означает, что логическая MBox-сессия здорова.

TCP и управление используют надёжные HTTP/3 streams. UDP приложений может идти через отдельный аутентифицированный DATAGRAM или надёжный stream path в зависимости от выбранного режима. DATAGRAM работает best effort и может быть недоступен; строгий DATAGRAM-режим может отбросить UDP. Прямого UDP-обхода через физическую сеть нет.

## Проверки

```bash
cd native-quic
go vet ./...
go test -race -count=1 ./...
```

Используйте текущую [архитектуру RC2](../docs/ru/ARCHITECTURE.md), [руководство UDP](../docs/ru/UDP.md) и [инструкцию TLS](../docs/ru/QUIC_TLS_ROTATION.md). TLS-runbook содержит исторический контекст развёртывания; перед эксплуатацией проверяйте сертификаты, доверие CA/leaf и конфигурацию работающего gateway на реальном хосте.
