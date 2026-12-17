# Установка сервера — MBox 1.0.0-rc.3

[English](../SERVER_QUICKSTART.md) · [Администрирование](ADMIN.md) · [Эксплуатация Origin](ORIGIN_OPERATIONS.md) · [Состояние RC3](STATUS.md)


В RC3 используется путь клиент/Origin MBD3-only. Legacy MBD1/MBD2 OPEN отклоняется. Используйте только артефакты Origin, собранные и проверенные из согласованной ревизии выпуска RC3. В release checklist фиксируются точная ревизия исходников, идентичность артефактов и контрольные суммы.

## Чистая установка

Используйте поддерживаемый Linux VPS с systemd, административным доступом, необходимыми build-пакетами, настроенными TLS/ingress и работающим локальным SOCKS5-egress. FastCGI shared hosting необязателен; relay является входом, а не выходом.

Получите точную проверенную ревизию исходников. Пока тег RC3 не опубликован, используйте проверенную ветку/коммит, а не предполагаемый тег:

```bash
git clone https://github.com/RegSirius06/mbox.git
cd mbox
git checkout --detach ebbb5a9e6e657f11d6271e8b4d1001dcccb7590c

bash install.sh --help
bash install.sh --check
```

`--check` — предварительная проверка, а не тест успешной установки. Только для действительно пустого хоста:

```bash
sudo bash install.sh --fresh-install
mboxctl doctor
mboxctl config validate
```

Не используйте `--fresh-install` на существующем развёртывании. Сохраняйте резервные копии ключей сервера, конфигурации, SQLite и данных подписок.

## Существующее развёртывание

Запланируйте окно обслуживания. Сохраните `/etc/mbox/mbox.conf`, ключи сервера, состояние пользователей SQLite, состояние подписок и конфигурацию локального relay. Подготовьте согласованные клиентские и Origin-артефакты до изменения любой из сторон.

```bash
bash install.sh --check
sudo bash install.sh --upgrade-origin
sudo bash install.sh --with-subscriptions
mboxctl config validate
mboxctl doctor
```

Обновление Origin может перезапустить службу и привести к переподключению сессий. Установка подписок/панели выполняется отдельно. Caddy, удалённый REG.RU relay и действующий QUIC gateway этими командами автоматически не мигрируют. Проверяйте каждый компонент отдельно и сохраняйте выведенные пути резервных копий.

## После установки

- Убедитесь, что Origin и локальный SOCKS5 upstream работают.
- Проверьте явные значения `egress_id` в выдаваемых профилях.
- Проверьте получение подписки через нужный TLS frontend.
- Проверьте реальное клиентское подключение и фактический IP выхода.
- Отдельно проверьте QUIC и HTTPS ingress.
- Не открывайте admin или SOCKS5-порты в публичный Интернет.

См. [руководство Origin](ORIGIN_OPERATIONS.md), [администрирование](ADMIN.md), [подписки](MBOX_SUBSCRIPTIONS.md) и [ограничения shared hosting](REG_RU_SHARED_HOSTING.md).

Управление ротацией доступно в мониторинге панели и через `mboxctl relay rotation status`. [Режимы и ограничения](REG_RU_SHARED_HOSTING.md).
