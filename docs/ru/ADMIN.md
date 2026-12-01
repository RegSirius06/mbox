# Администрирование — 1.0.0-beta.5.1
[English](../ADMIN.md) · [Установка](SERVER_QUICKSTART.md)

По умолчанию оставляйте панель приватной. На рабочей машине выполните `ssh -N -L 127.0.0.1:8765:/run/mbox-admin/admin.sock root@YOUR_VPS` и откройте `http://127.0.0.1:8765/`. Публичный доступ опционален и требует явной настройки TLS/контроля доступа; см. [доступ к панели](MBOX_ADMIN_PUBLIC_ACCESS.md).

В панели доступны пользователи, срок действия, лимиты одновременных сессий, подписки, входы и выходы по странам. Настройте явные ID выходов и рабочие локальные SOCKS5. Входные URL и выходы — разные объекты. Неявного legacy-выхода для отсутствующего egress нет. Сохраняйте стабильные ID, PSK и URL подписок. Проверяйте выход с VPS и обновлённого клиента. Не выставляйте SOCKS5 или панель напрямую в интернет.

Примеры CLI (замените имя пользователя):

```bash
mboxctl user add alice --max-devices 2 --days 30
mboxctl user devices alice 3
mboxctl user expiry alice --days 30
mboxctl resources
mboxctl config validate
mboxctl doctor
mboxctl backup list
```

Лимиты одновременных сессий — не аппаратная регистрация устройств. Сохраняйте резервные копии `/etc/mbox/mbox.conf`, генерируемого `server.json`, ключей, `/var/lib/mbox/users.db` и данных подписок; не публикуйте их. Проверьте права конфигурации выходов (`root:mbox 0640`). Используйте штатные операции конфигурации/CLI вместо ручной правки runtime JSON. См. [подписки](MBOX_SUBSCRIPTIONS.md), [ресурсы](RESOURCES.md) и [shared hosting](REG_RU_SHARED_HOSTING.md).
