# MBox 1.0.0 Control Center

[Connect over SSH](ADMIN.md) · [Periods and quotas](PERIODS.md) · [Русский](ru/ADMIN_SCREENS.md)

The first nine screenshots show a local panel with sample data. The last two examples come from a live installation. The panel is in Russian, with a choice of English or Russian field labels in Configuration. Select an image to enlarge it.

**Overview and active sessions**
[![Overview and active sessions](assets/admin-overview.png)](assets/admin-overview.png)

**Create a client or search by ID**
[![Create a client or search by ID](assets/admin-clients.png)](assets/admin-clients.png)

**Use the three-dot menu to manage one client**
[![Use the three-dot menu to manage one client](assets/admin-client.png)](assets/admin-client.png)

**Device limits, traffic and billing periods**
[![Device limits, traffic and billing periods](assets/admin-quota.png)](assets/admin-quota.png)

**Subscription name, entry points and exits**
[![Subscription name, entry points and exits](assets/admin-subscriptions.png)](assets/admin-subscriptions.png)

**HTTPS relay settings**
[![HTTPS relay settings](assets/admin-relay-en.png)](assets/admin-relay-en.png)

**Message sizes and timing. Hover over a field label to see its configuration key.**
[![Message sizes and timing. Hover over a field label to see its configuration key.](assets/admin-config-en.png)](assets/admin-config-en.png)

**Built-in sites. On a shared HTTPS host, check the shared Caddy route before making changes.**
[![Built-in sites. On a shared HTTPS host, check the shared Caddy route before making changes.](assets/admin-site.png)](assets/admin-site.png)

**Repeatable background traffic simulation. No network requests are sent.**
[![Repeatable background traffic simulation. No network requests are sent.](assets/admin-simulation.png)](assets/admin-simulation.png)

## Checks on a live server

### Shared port 443

In Management (Управление), select Sites (Сайты) and the shared Caddy route check (Общий Caddy · проверить маршрут). Here, `FILES_OK` confirms the site file check and `ROUTE_DIFF_OK` indicates that the other handlers were preserved. The result `ROUTE_ALREADY_INSTALLED` means the configuration already contains the route. There is no need to apply it again. Check public HTTPS access separately on the VPS site tab (Сайт VPS).

[![Caddy reports that the shared route is already installed](assets/admin-shared-caddy.png)](assets/admin-shared-caddy.png)

### One client over HTTPS

One client loaded photos in Telegram during this 181-second sample. FastCGI CPU usage peaked at about 21% of one core and resident memory (RSS) reached 15.6 MiB. The bottom chart shows zero or one active slot at each sample. A slot can be free between requests while the VPN stays connected. This example cannot establish how many clients the host can support.

[![FastCGI CPU usage, resident memory and active slots](assets/admin-fastcgi.png)](assets/admin-fastcgi.png)
