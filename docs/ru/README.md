# Документация — MBox 1.0.0-rc.2
<!-- Document lineage: this RC2 page supersedes the corresponding 1.0.0-rc.2 candidate documentation. -->

[English](../README.md) · [Главная проекта](../../README.ru.md) · [Примечания к выпуску](../../RELEASE_NOTES.ru.md)


Этот указатель разделяет актуальные руководства RC2 и исторические исследования beta/RC1. Все действующие руководства оператора, выпуска и безопасности поддерживаются в паре на русском и английском языках. Исторические записи beta/RC1 сохраняются на исходном языке там, где перевод изменил бы или продублировал исходные свидетельства; они не являются действующими инструкциями RC2.

## Актуальные руководства RC2

| Тема | English | Русский |
|---|---|---|
| Android | [Getting started](../GETTING_STARTED.md) | [Начало работы](GETTING_STARTED.md) |
| Установка Origin | [Server quickstart](../SERVER_QUICKSTART.md) | [Установка сервера](SERVER_QUICKSTART.md) |
| Эксплуатация Origin | [Operations handbook](../ORIGIN_OPERATIONS.md) | [Эксплуатация Origin](ORIGIN_OPERATIONS.md) |
| Веб-администрирование | [Admin panel](../ADMIN.md) | [Панель администратора](ADMIN.md) |
| Архитектура | [Architecture](../ARCHITECTURE.md) | [Архитектура](ARCHITECTURE.md) |
| Границы безопасности | [Security](../SECURITY.md) | [Безопасность](SECURITY.md) |
| Тесты и свидетельства | [Testing](../TESTING.md) | [Тестирование](TESTING.md) |
| Состояние выпуска | [RC2 acceptance](../STATUS.md) | [Состояние RC2](STATUS.md) |
| Свидетельства установщика | [Origin install acceptance](../RC2_ORIGIN_INSTALL_ACCEPTANCE.md) | [Приёмка установки Origin](RC2_ORIGIN_INSTALL_ACCEPTANCE.md) |
| Физический аудит | [Android leak audit](../RC2_PHYSICAL_LEAK_AUDIT.md) | [Физический аудит Android](RC2_PHYSICAL_LEAK_AUDIT.md) |
| Реализация RC2 | [Acceptance record](../RC2_ACCEPTANCE.md) | [Запись о реализации](RC2_ACCEPTANCE.md) |

## Справочники администратора

- [CLI reference](../MBOXCTL_REFERENCE.md)
- [Подписки](MBOX_SUBSCRIPTIONS.md)
- [Совместимость сетей](NETWORK_COMPATIBILITY.md)
- [Сетевая диагностика](NETWORK_DIAGNOSTICS.md)
- [Справка по Noise](NOISE.md)
- [UDP transport](UDP.md)
- [QUIC DATAGRAM](QUIC_DATAGRAM_DESIGN.md)
- [Ротация TLS](QUIC_TLS_ROTATION.md)
- [Справочник инструментов](TOOLS_REFERENCE.md)
- [REG.RU shared hosting](REG_RU_SHARED_HOSTING.md)

Документы, зависящие от провайдера, сертификата, развёрнутого relay или конфигурации сервера, перед использованием нужно сверять с реальным развёртыванием.

## Исследование безопасности

- [Обзор безопасности RC2](../../security/README.ru.md)
- [Указатель формального исследования RC2](../../security/rc2/README.ru.md)
- [Человекочитаемый каталог теорем](../../security/rc2/THEOREMS.ru.md)
- [Граница формальной архитектуры](../../security/rc2/ARCHITECTURE.ru.md)
- [Машинные свидетельства v3.3](../../security/rc2/evidence/v3.3/)
- [Условная композиция](../../security/rc2/composition/README.ru.md)

## Исторические материалы

Файлы с названиями `BETA*`, `RC1_*` или датой прежнего аудита сохраняются как исторические свидетельства. В них могут встречаться устаревшие команды, идентификаторы релизов и результаты приёмки. Для эксплуатации RC2 используйте актуальные руководства выше. В частности:
- `docs/archive/` содержит сохранённые заметки прошлых релизов;
- `docs/release-issues/` содержит материалы отдельных задач;
- `docs/RC1_*` и `security/formal/*RC1*` описывают миграцию RC1 или исследовательскую базу RC1.

Исторические материалы не удаляются только потому, что появился новый релиз: их исходный версионный контекст является частью свидетельств.
