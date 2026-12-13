> **Исторический материал — не инструкция для RC2.** Здесь сохранены проектные решения, команды и свидетельства периода указанной beta/RC1. Для текущей эксплуатации используйте [документацию MBox RC2](../ru/README.md) и [состояние приёмки RC2](../ru/STATUS.md).

<!-- MBOX-BETA52-DOCS -->


# Stealth / camouflage

<!-- MBOX-BETA4-CURRENT-DOCS -->




[English](../STEALTH.md)

MBox использует обычный HTTPS frontend на shared hosting, generic HTTP failures для invalid probes, случайные batch/padding/Noise chunk boundaries и jitter/backoff.

В текущей Android-ветке внешний HTTPS делает Chromium Cronet, а не Go TLS/HTTP. Это убирает очевидный Go implementation fingerprint и делает сетевой профиль более browser-like, но не гарантирует точную идентичность Chrome и не обещает проход любого DPI.

В прежней beta QUIC был выключен; в beta 4 есть отдельный QUIC/HTTP3 путь, а HTTPS использует HTTP/2. Go stack оставлен только для A/B/per-IP диагностики.

Текущая Cronet-ветка ещё не проходила полевой тест в БС; MegaFon неизвестен, `.ru` — тестовая гипотеза.
