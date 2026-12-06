# Архитектура — MBox 1.0.0-rc.1

<!-- MBOX-RC1-DOCS -->
> **1.0.0-rc.1 — подготовка релиз-кандидата (не опубликован).** Android versionCode 15; для публикации необходимы итоговый подписанный APK и приёмка. [Статус и условия выпуска](STATUS.md).

[English](../ARCHITECTURE.md) · [Безопасность](SECURITY.md) · [История интеграции](../BETA52_MBD3_INTEGRATION.md)

Android VpnService/TUN → HEV → приватный Unix IPC с проверкой UID → Go core. В MBD3 прикладной mux работает поверх одной логической APTCP-сессии; физический carrier использует усиленный Noise и HTTP record v2 через QUIC/HTTP3 или HTTPS/Cronet, опционально FastCGI. Origin использует приватный внутрипроцессный APTCP bridge, логический mux и разрешённый SOCKS5-выход. Только MBD3; MBD2 OPEN отклоняется; beta-версия криптографического протокола несовместима. См. [локальный IPC](../../security/LOCAL_IPC_RC1.md), [спецификацию](../../security/FORMAL_SECURITY.md) и [refinement](../../security/formal/REFINEMENT_FINAL_RC1.md).

Аутентифицированный OPEN связывает аккаунт, устройство, явный egress и протокол; RESUME дополнительно связывает логический ID и proof. Generation защищает от устаревших carrier. MBD2/MBD3 — маркеры OPEN, отличные от подписки v2 и record v2. MBD1/MBD2 и неявный выход не поддерживаются. Неверный egress не должен подменяться другим.

Защищённый stateless preflight аутентифицирует кандидата без создания/замены логической сессии. RESUME выполняет только выбранный carrier. APTCP может сохранять TCP и управление UDP-ассоциациями при обычной замене carrier; полный offline или уничтоженное логическое состояние требуют новой сессии. UDP payload не воспроизводится через APTCP, идёт через текущий аутентифицированный DATAGRAM или streams. См. [UDP](UDP.md).

Android supervisor управляет новыми запусками ядра, fail-closed TUN/HEV и ожиданием физической сети. MBD3 имеет ограниченное восстановление carrier и создание новой сессии; резервного протокола нет. См. [миграцию](RC1_MBD3_ONLY.md). Это не бесшовный multipath; CONNECTED не доказывает доступность выхода или всех приложений.

Relay/gateway — входы, не выходы. Разные страны выхода не обязаны быть независимыми Origin. Маршрутизация SOCKS5 внешняя по отношению к MBox; см. [sing-box](SINGBOX.md).
