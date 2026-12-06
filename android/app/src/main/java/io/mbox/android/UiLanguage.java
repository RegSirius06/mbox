package io.mbox.android;

import android.content.Context;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

/** Small, app-local EN/RU preference; does not change VPN configuration or Android's global locale. */
final class UiLanguage {
    private static final String PREFS = "mbox-ui-language";
    private static final String KEY = "selection";
    private static final Map<String, String> RU = new HashMap<>();

    static {
        String[][] entries = {
            {"GitHub · Releases", "GitHub · Релизы"},
            {"Telegram community", "Сообщество в Telegram"},
            {"Telegram · Community", "Telegram · Сообщество"},
            {"No browser available", "Не найден браузер"},
            {"MBox", "MBox"}, {"PRIVATE CONNECTION", "ЗАЩИЩЁННОЕ СОЕДИНЕНИЕ"},
            {"Your connection, under your control.", "Ваше соединение под вашим контролем."},
            {"Connect", "Подключиться"}, {"Disconnect", "Отключиться"},
            {"Stop connection", "Остановить подключение"},
            {"Profiles & settings", "Профили и настройки"},
            {"Choose profile", "Выбрать профиль"},
            {"Choose subscription", "Выбрать подписку"},
            {"Update profile", "Обновить профиль"},
            {"Updating profile…", "Обновление профиля…"},
            {"Import profile", "Импортировать профиль"},
            {"Profile: ", "Профиль: "}, {"No profile", "Нет профиля"},
            {"No profile imported", "Профиль не импортирован"},
            {"Import an mbox:// profile", "Импортируйте профиль mbox://"},
            {"Ready", "Готово"}, {"Waiting for physical network…", "Ожидание мобильной сети или Wi-Fi…"},
            {"Connecting via ", "Подключение через "}, {"Connected via ", "Подключено через "},
            {"Recovering ", "Восстановление "}, {"Error: ", "Ошибка: "},
            {"Verifying remote ", "Проверка удалённой сессии "},
            {" session…\n", "…\n"}, {"Cause: ", "Причина: "},
            {"‹  Back", "‹  Назад"},
            {"Expand a subscription to select a location or measure its QUIC / HTTPS response time.",
             "Раскройте подписку, чтобы выбрать локацию или измерить время ответа QUIC / HTTPS."},
            {"Import another profile", "Импортировать ещё один профиль"},
            {"Settings", "Настройки"}, {"Everything you need, in one place.", "Всё необходимое в одном месте."},
            {"Profiles & subscriptions", "Профили и подписки"},
            // MBOX_BETA5_SIMPLE_PROFILE_HUB: plain-language connection management.
            {"Choose a connection or add a new one.", "Выберите подключение или добавьте новое."},
            {"CURRENT CONNECTION", "СЕЙЧАС ВЫБРАНО"},
            {"Change location", "Выбрать выход"},
            {"Choose a saved location, even while connected", "Выбрать страну даже при подключённом VPN"},
            {"Add connection", "Добавить подключение"},
            {"Paste a profile link or subscription URL", "Вставить ссылку на профиль или подписку"},
            {"My subscriptions", "Мои подписки"},
            {"View and update saved subscriptions", "Посмотреть и обновить сохранённые подписки"},
            {"More options", "Дополнительно"},
            // MBOX_BETA5_PROFILE_HUB_CATALOG_FIX
            {"Saved profiles", "Сохранённые профили"},
            // MBOX_BETA5_SUBSCRIPTION_BRANDING_V1
            {"Local profiles", "Локальные профили"},
            {"Imported links saved on this device (no automatic updates)", "Импортированные ссылки на устройстве (без автообновления)"},
            {"Choose connection", "Выбрать подключение"},
            {"Select a server or exit, even while connected", "Выбрать сервер или выход, даже при активном VPN"},
            {"Update all or manage a saved direct profile", "Обновление и управление прямым профилем"},
            {"Update all subscriptions", "Обновить все подписки"},
            {"Use saved direct profile", "Выбрать сохранённый прямой профиль"},
            {"Delete saved direct profile", "Удалить сохранённый прямой профиль"},
            {"Disconnect VPN to edit saved subscriptions or delete profiles.",
             "Для обновления подписок и удаления профилей отключите VPN."},
            {"Tap a subscription to choose a location or update it.",
             "Нажмите на подписку, чтобы выбрать страну или обновить её."},
            {"No subscriptions saved yet.", "Подписок пока нет."},
            {"Choose location, update or remove", "Выбор страны, обновление или удаление"},
            {"Paste an HTTPS subscription URL", "Вставить HTTPS-ссылку на подписку"},
            {"Get the latest available locations", "Получить актуальный список стран"},
            {"Choose location", "Выбрать страну"},
            {"Manage accounts and endpoints", "Управление профилями и точками входа"},
            {"Import a link", "Импортировать ссылку"},
            {"Add an mbox:// profile or HTTPS subscription", "Добавить профиль mbox:// или HTTPS-подписку"},
            {"Language", "Язык"}, {"Use device language or choose manually", "Язык устройства или ручной выбор"},
            {"Profiles", "Профили"}, {"Your current connection and subscriptions.", "Ваши подключения и подписки."},
            {"ACTIVE PROFILE", "АКТИВНЫЙ ПРОФИЛЬ"}, {"Subscriptions", "Подписки"},
            {"View and switch saved subscriptions", "Просмотреть и переключить подписки"},
            {"Manage all subscriptions", "Управление подписками"},
            {"Select, refresh or remove saved subscriptions", "Выбрать, обновить или удалить сохранённые подписки"},
            {"Refresh all subscriptions", "Обновить все подписки"},
            {"Download fresh profiles for all subscriptions", "Получить свежие профили всех подписок"},
            {"Choose endpoint", "Выбрать точку входа"},
            {"Available while VPN is stopped", "Доступно при выключенном VPN"},
            {"Paste profile / subscription", "Вставить профиль или подписку"},
            {"Review before importing", "Проверка перед импортом"},
            {"Import from clipboard", "Импортировать из буфера"},
            {"Read a link from your clipboard", "Получить ссылку из буфера обмена"},
            {"Add HTTPS subscription", "Добавить HTTPS-подписку"},
            {"Import a URL", "Импортировать URL"},
            {"Use direct profile", "Выбрать прямой профиль"},
            {"Activate a saved direct profile", "Включить сохранённый прямой профиль"},
            {"Delete direct profile", "Удалить прямой профиль"},
            {"Remove local direct credentials with confirmation", "Удалить локальные данные с подтверждением"},
            {"Subscriptions", "Подписки"},
            {"Manage and refresh your saved subscriptions.", "Управление и обновление сохранённых подписок."},
            {"Manage subscription", "Управление подпиской"},
            {"Add subscription", "Добавить подписку"},
            {"Import another HTTPS subscription", "Импортировать ещё одну HTTPS-подписку"},
            {"Delete profile", "Удаление профиля"},
            {"Remove this profile from this device only. Server credentials remain valid until revoked by an administrator.",
             "Удалить профиль только с этого устройства. Серверный доступ продолжит действовать до отзыва администратором."},
            {"I understand this removes local profile data", "Я понимаю, что локальные данные профиля будут удалены"},
            {"Delete local profile", "Удалить локальный профиль"},
            {"Profile removed", "Профиль удалён"},
            {"Language selection", "Выбор языка"},
            {"The app follows your device language unless you choose otherwise.",
             "По умолчанию используется язык устройства."},
            {"System default", "Как на устройстве"},
            {"Follow device language", "Следовать языку устройства"},
            {"Russian", "Русский"}, {"English", "Английский"},
            {"Use Russian", "Использовать русский"}, {"Use English", "Использовать английский"},
            {"Diagnostics", "Диагностика"}, {"Live, read-only connection status.", "Текущее состояние соединения, только чтение."},
            {"Connection status and advanced settings.", "Состояние соединения и расширенные настройки."},
            {"Bug reporting", "Сообщить об ошибке"},
            {"Report a problem and attach an event log", "Опишите проблему и приложите журнал событий"},
            {"Export event logs", "Экспорт журнала событий"},
            {"Save a local event journal for support", "Сохранить локальный журнал для обращения в поддержку"},
            {"Document picker unavailable", "Не удалось открыть выбор файла"},
            {"Event log exported", "Журнал событий сохранён"},
            {"Event log export failed", "Не удалось сохранить журнал событий"},
            {"Transport settings", "Настройки транспорта"},
            {"Transport laboratory", "Лаборатория транспорта"},
            {"Debug build only", "Только debug-сборка"},
            {"Transport mode", "Режим транспорта"},
            {"Choose transport (debug only)", "Выбрать транспорт (только debug)"},
            {"UDP Lab: STUN through VPN", "UDP Lab: STUN через VPN"},
            {"Run debug UDP probe", "Проверить UDP в debug-режиме"},
            {"Import MBox profile", "Импортировать профиль MBox"},
            {"Import pasted link", "Импортировать вставленную ссылку"},
            {"Manual import", "Импорт вручную"},
            {"MBox settings", "Настройки MBox"},
            {"MBox subscriptions", "Подписки MBox"},
            {"Select MBox endpoint", "Выбор точки входа MBox"},
            {"Add MBox subscription", "Добавить подписку MBox"},
            {"Profile import failed", "Ошибка импорта профиля"},
            {"Confirm MBox profile", "Подтвердить профиль MBox"},
            {"Unsafe developer options", "Небезопасные параметры разработчика"},
            {"Remove subscription?", "Удалить подписку?"},
            {"MBox UDP laboratory", "Лаборатория UDP MBox"},
            {"Auto (recommended)", "Авто (рекомендуется)"},
            {"Cancel", "Отмена"}, {"Close", "Закрыть"}, {"OK", "ОК"},
            {"Import", "Импортировать"}, {"Review", "Проверить"},
            {"Remove", "Удалить"}, {"Add", "Добавить"},
            {"Replace profile", "Заменить профиль"}, {"Refresh", "Обновить"},
            {"Use subscription", "Выбрать подписку"},
            {"Choose endpoint", "Выбрать точку входа"},
            {"Refresh subscription", "Обновить подписку"},
            {"Remove locally", "Удалить локально"},
            {"Refresh all subscriptions", "Обновить все подписки"},
            {"Copy", "Копировать"}, {"Paste", "Вставить"},
            {"Clipboard is empty", "Буфер обмена пуст"},
            {"Import profile first", "Сначала импортируйте профиль"},
            {"Subscription saved", "Подписка сохранена"},
            {"Subscription selected", "Подписка выбрана"},
            {"Subscription updated", "Подписка обновлена"},
            {"Subscription update in progress", "Подписка обновляется"},
            {"Direct profile selected", "Прямой профиль выбран"},
            {"Disconnect VPN before changing profiles", "Отключите VPN перед сменой профиля"},
            {"Disconnect the VPN before switching transport", "Отключите VPN перед сменой транспорта"},
            {"No profile imported yet", "Профиль ещё не импортирован"},
            {"Starting…", "Запуск…"},
            {"Connecting…", "Подключение…"},
            {"Disconnecting…", "Отключение…"},
            {"Retry", "Повторить"},
            {"Switching VPN profile…", "Переключение профиля VPN…"},
            {"Subscription", "Подписка"},
            {"Back to MBox", "Вернуться в MBox"},
            {"Review unsafe options", "Проверить небезопасные параметры"},
            {"Import unsafe profile", "Импортировать небезопасный профиль"},
            {"mbox://… or https://…/api/v2/…", "mbox://… или https://…/api/v2/…"},
            {"Failed to save language preference", "Не удалось сохранить язык"},
            {"Subscription removed", "Подписка удалена"},
            {"Connection transition in progress", "Выполняется переключение подключения"},
            {"Profile selected", "Профиль выбран"},
            {"Profile operation in progress", "Выполняется операция с профилем"},
            {"VPN is already starting or running", "VPN уже запускается или работает"},
            {"Could not request VPN permission", "Не удалось запросить разрешение VPN"},
            {"VPN permission denied", "Разрешение VPN отклонено"},
            {"Could not start VPN service", "Не удалось запустить службу VPN"},
            {"Event logs cleared", "Журнал событий очищен"},
            {"Unknown import error", "Неизвестная ошибка импорта"},
            {"Cannot read saved profiles", "Не удалось прочитать сохранённые профили"},
            {"Cannot read saved subscriptions", "Не удалось прочитать сохранённые подписки"},
            {"Profile selection failed", "Не удалось выбрать профиль"},
            {"No document picker installed", "Не установлено приложение для выбора файла"},
            {"Could not read a valid .mbox profile file", "Не удалось прочитать корректный файл профиля .mbox"},
            {"VPN started while downloading subscription", "VPN запущен во время загрузки подписки"},
            {"VPN started while refreshing subscription", "VPN запущен во время обновления подписки"},
            {"VPN started while refreshing subscriptions", "VPN запущен во время обновления подписок"},
            {"Auto: prefer QUIC, fall back to HTTPS via REG.RU", "Авто: приоритет QUIC, резервный HTTPS через REG.RU"},
            {"HTTPS only: REG.RU relay", "Только HTTPS: ретранслятор REG.RU"},
            {"QUIC only: direct VPS UDP", "Только QUIC: прямой UDP до VPS"},
            {"Transport: AUTO (QUIC → HTTPS via REG.RU) · tap for HTTPS", "Транспорт: АВТО (QUIC → HTTPS через REG.RU) · нажмите для HTTPS"},
            {"Transport: HTTPS via REG.RU · tap for QUIC", "Транспорт: HTTPS через REG.RU · нажмите для QUIC"},
            {"Transport: QUIC direct to VPS · tap for AUTO", "Транспорт: QUIC напрямую до VPS · нажмите для АВТО"},
            {"Physical network lost; waiting for reconnection…", "Физическая сеть потеряна; ожидание восстановления…"},
            {"Physical network changed; renewing MBox session…", "Физическая сеть изменилась; обновление сессии MBox…"},
            {"Preparing protected VPN interface and HEV…", "Подготовка защищённого интерфейса VPN и HEV…"},
            {"Auto recovery stopped; manual retry required", "Автовосстановление остановлено; повторите вручную"},
            {"Recovering authenticated MBox session…", "Восстановление аутентифицированной сессии MBox…"},
            {"Preparing protected carriers…", "Подготовка защищённых транспортов…"},
            {"Refreshing protected carrier gateways…", "Обновление защищённых транспортных шлюзов…"},
            {"Core exited; restarting transport…", "Ядро завершило работу; перезапуск транспорта…"},
            {"Connection failed; replacing transport session…", "Ошибка соединения; замена транспортной сессии…"},
            {"Waiting for physical Wi-Fi/mobile network…", "Ожидание физической сети Wi-Fi или мобильной сети…"},
            {"Physical network available; selecting transport…", "Физическая сеть доступна; выбор транспорта…"},
            {"Recovery deferred while screen is off", "Восстановление отложено до включения экрана"},
            {"Switching MBox profile…", "Переключение профиля MBox…"},
            {"Switching authenticated profile…", "Переключение аутентифицированного профиля…"},
            {"MBox: profile switch failed; traffic blocked", "MBox: не удалось сменить профиль; трафик заблокирован"},
            {"Checking imported MBox profile…", "Проверка импортированного профиля MBox…"},
            {"Preparing protected carrier gateways…", "Подготовка защищённых транспортных шлюзов…"},
            {"Local transport ready; preparing encrypted MBox session…", "Локальный транспорт готов; подготовка зашифрованной сессии MBox…"},
            {"Starting MBox core and remote authentication…", "Запуск ядра MBox и удалённой аутентификации…"},
            {"Checking authenticated remote response…", "Проверка аутентифицированного ответа сервера…"},
            {"Waiting for traffic or wake…", "Ожидание трафика или пробуждения…"},
            {"MBD3 recovering authenticated carrier…", "MBD3: восстановление аутентифицированного транспорта…"},
            {"MBD3 resume budget exhausted; restarting session…", "MBD3: исчерпаны попытки восстановления; перезапуск сессии…"},
            {"Remote MBox session opened; checking Noise…", "Удалённая сессия MBox открыта; проверка Noise…"},
            {"Noise authenticated; starting local SOCKS…", "Noise аутентифицирован; запуск локального SOCKS…"},
            {"Local SOCKS ready; verifying remote heartbeat…", "Локальный SOCKS готов; проверка связи с сервером…"},
            {"VPN recovery requires manual retry", "Для восстановления VPN требуется повторная попытка вручную"},
            {"VPN shutdown failed", "Не удалось остановить VPN"},
            {"Underlying network changed", "Физическая сеть изменилась"},
            {"HEV tun2socks terminated", "HEV tun2socks завершил работу"},
            {"VPN stopped", "VPN остановлен"},
            {"QUIC is not configured in the imported profile", "QUIC не настроен в импортированном профиле"},
            {"Android VPN requires Cronet fail-closed transport; Go HTTP is diagnostic-only", "Android VPN требует защищённый транспорт Cronet; Go HTTP доступен только для диагностики"},
            {"No physical network available for encrypted transport", "Нет физической сети для зашифрованного транспорта"},
            {"Local transport exceeded 30-second attempt", "Локальный транспорт не запустился за 30 секунд"},
            {"MBox core startup exceeded 30-second attempt", "Ядро MBox не запустилось за 30 секунд"},
            {"MBox core not ready within 30-second attempt", "Ядро MBox не готово за 30 секунд"},
            {"MBox core exited before remote verification", "Ядро MBox завершилось до проверки сервера"},
            {"Remote MBox session not verified within 30-second attempt", "Удалённая сессия MBox не проверена за 30 секунд"},
            {"Cannot create profile catalog", "Не удалось создать каталог профилей"},
            {"Direct profile catalog is full", "Каталог прямых профилей заполнен"},
            {"Local profile identity collision", "Совпадение идентификаторов локальных профилей"},
            {"Could not migrate selected local profile", "Не удалось перенести выбранный локальный профиль"},
            {"Unknown direct profile", "Неизвестный прямой профиль"},
            {"Profile identity mismatch", "Идентификатор профиля не совпадает"},
            {"Cannot delete saved direct profile", "Не удалось удалить сохранённый прямой профиль"},
            {"No unique subscription ID", "Не удалось получить уникальный ID подписки"},
            {"Invalid subscription ID", "Некорректный ID подписки"},
            {"Invalid egress ID", "Некорректный ID выхода"},
            {"UDP routing (developer)", "Передача UDP (для разработчиков)"},
            {"AUTO / STREAMS only / DATAGRAM only", "АВТО / только STREAMS / только DATAGRAM"},
            {"Check public UDP IP through active MBox VPN", "Проверить публичный IP для UDP через активный MBox VPN"},
            {"Clear event logs", "Очистить журнал событий"},
            {"Delete a app's journal", "Удалить журнал приложения"},
            {"Delete locally stored event logs?", "Удалить локальный журнал событий?"},
            {"Clear", "Очистить"},
            {"A successful STUN response is not a leak audit.", "Успешный ответ STUN не доказывает отсутствие утечек."},
            {"These options can expose metadata or create a stable traffic fingerprint. Import only for an explicit diagnostic session.", "Эти параметры могут раскрывать метаданные или создавать устойчивый отпечаток трафика. Импортируйте только для целенаправленной диагностики."},
            {"UDP STUN: VPN not connected", "UDP STUN: VPN не подключён"},
            {"UDP LAB: ConnectivityManager unavailable", "UDP LAB: ConnectivityManager недоступен"},
            {"UDP LAB: no VPN Network (refusing physical network)", "UDP LAB: нет сети VPN (физическая сеть не используется)"},
            {"State: ", "Состояние: "},
            {"Maintenance: ", "Поддержание соединения: "},
            {"Preflight RTT (last test): ", "RTT проверки (последний тест): "},
            {"Protocol: ", "Протокол: "},
            {"Transport: ", "Транспорт: "},
            {"Phase: ", "Этап: "},
            {"Connection attempts: ", "Попытки подключения: "},
            {"Recovery attempts: ", "Попытки восстановления: "},
            {"Connected for: ", "Время подключения: "},
            {"Notifications allowed: ", "Уведомления разрешены: "},
            {"Notification channel: ", "Канал уведомлений: "},
            {"Notification posted by app: ", "Уведомление опубликовано: "},
            {"Last error: ", "Последняя ошибка: "},
            {"QUIC DATAGRAM: ", "QUIC DATAGRAM: "},
            {"Event journal: ", "Журнал событий: "},
            {"Read-only statistics since application process start.", "Статистика с запуска процесса приложения (только чтение)."},
            {"missing (VPN service not started)", "отсутствует (служба VPN не запущена)"},
            {"blocked by channel settings", "заблокирован настройками канала"},
            {"silent (importance ", "без звука (важность "},
            {"enabled (importance ", "включён (важность "},
            {"true", "да"},
            {"false", "нет"},
            {"off", "выкл."},
            {"active", "активен"},
            {"unavailable (DATAGRAM-only)", "недоступен (только DATAGRAM)"},
            {"streams fallback", "резервный режим STREAMS"},
            {"unavailable (disk error)", "недоступен (ошибка диска)"},
            {"enabled (max 2 x 512 KiB)", "включён (не более 2 × 512 КиБ)"},
            {"No core sample yet", "Данные ядра ещё не получены"},
            {"Core build: ", "Сборка ядра: "},
            {"TCP queued UP / DOWN bytes: ", "TCP: байты в очереди UP / DOWN: "},
            {"UDP local input / queued DOWN packets: ", "UDP: локальные входящие / пакеты DOWN в очереди: "},
            {"UDP local input / queued DOWN bytes: ", "UDP: локальные входящие / байты DOWN в очереди: "},
            {"TCP streams / UDP flows: ", "Потоки TCP / UDP: "},
            {"Core sample age: ", "Возраст данных ядра: "},
            {"Last core fatal event: ", "Последняя критическая ошибка ядра: "},
            {"STOPPED", "Остановлен"},
            {"DISCONNECTED", "Нет сети"},
            {"CONNECTING", "Подключение"},
            {"VERIFYING", "Проверка"},
            {"RECOVERING", "Восстановление"},
            {"CONNECTED", "Подключён"},
            {"FAILED", "Ошибка"},
            {"SWITCHING", "Переключение"},
            {"STOPPING", "Отключение"},
            {"Waiting for physical network", "Ожидание физической сети"},
            {"Device is asleep; VPN is waiting for recovery", "Устройство спит; VPN ожидает восстановления"},
            {"Profile switch failed; VPN remains protected", "Не удалось переключить профиль; VPN остаётся защищённым"},
            {"MBox profile not imported", "Профиль MBox не импортирован"},
            {"MBox core exited before SOCKS startup", "MBox core завершился до запуска SOCKS"},
            {"Android did not create a fail-closed VPN TUN", "Android не создал fail-closed VPN TUN"},
            {"HEV tun2socks failed to start; TUN remains fail-closed", "HEV tun2socks не запустился; TUN оставлен fail-closed"},
            {"Expected an MBox HTTPS subscription link", "Ожидается HTTPS-ссылка подписки MBox"},
            {"Subscription is too large", "Слишком большая подписка"},
            {"Unsupported subscription format", "Неподдерживаемый формат подписки"},
            {"Invalid subscription name", "Некорректное название подписки"},
            {"Invalid number of endpoints", "Недопустимое число точек входа"},
            {"Duplicate endpoint ID", "Повторяющийся ID точки входа"},
            {"Unsafe diagnostics settings in subscription", "Небезопасные диагностические настройки в подписке"},
            {"Subscription endpoints belong to different users or servers", "Входы подписки принадлежат разным пользователям или серверам"},
            {"Could not create subscription directory", "Не удалось создать каталог подписки"},
            {"Atomic replacement unavailable for protected subscription", "Нет атомарной замены для защищённой подписки"},
            {"Invalid HTTPS subscription link", "Некорректная HTTPS-ссылка подписки"},
            {"Maximum of 12 subscriptions", "Максимум 12 подписок"},
            {"Noise identity changed; manual reimport required", "Сменилась идентичность Noise; требуется ручной переимпорт"},
            {"No subscriptions", "Нет подписок"},
            {"Endpoint not found", "Нет такого входа"},
            {"Unsafe profile", "Небезопасный профиль"},
            {"Selected connection is unavailable. Choose it manually.", "Выбранное подключение недоступно. Выберите его вручную."},
            {"Subscription not found", "Подписка не найдена"},
            {"Could not remove local subscription", "Не удалось удалить локальную подписку"},
            {"Invalid hex", "Некорректный hex"},
            {"MBox link is too long", "MBox link слишком длинный"},
            {"Unsafe legacy provisioning via URL query is no longer supported", "Небезопасный legacy provisioning через URL query больше не поддерживается"},
            {"Not an MBox provisioning link", "Это не MBox provisioning link"},
            {"MBox profile is too large", "MBox profile слишком большой"},
            {"Unsupported MBox link version", "Неподдерживаемая версия MBox link"},
            {"Invalid client_id", "Некорректный client_id"},
            {"Invalid PSK", "Некорректный PSK"},
            {"Invalid server public key", "Некорректный server public key"},
            {"Incomplete QUIC profile", "Неполный QUIC профиль"},
            {"android_http_stack must be cronet or go", "android_http_stack должен быть cronet или go"},
            {"Could not create profile directory", "Не удалось создать каталог профиля"},
            {"Could not create profile generation", "Не удалось создать поколение профиля"},
            {"File system does not support atomic profile replacement", "Файловая система не поддерживает атомарную замену профиля"},
            {"Profile has no credential", "Профиль не содержит credential"},
            {"Could not atomically migrate PSK to Android Keystore", "Не удалось атомарно мигрировать PSK в Android Keystore"},
            {"Decrypted PSK is invalid", "Расшифрованный PSK повреждён"},
            {"Could not create temporary runtime directory", "Не удалось создать временный runtime-каталог"},
            {"MBox endpoint hostname is missing", "В профиле отсутствует hostname MBox endpoint"},
            {"Remote MBox endpoint must use HTTPS", "Удалённый MBox endpoint должен использовать HTTPS"},
            {"android_http_stack=go: diagnostic Go HTTPS fingerprint", "android_http_stack=go: диагностический Go HTTPS fingerprint"},
            {"network_debug=true: extended network logging", "network_debug=true: расширенное сетевое логирование"},
            {"deterministic_transport=true: reproducible traffic pattern", "deterministic_transport=true: воспроизводимый traffic pattern"},
            {"Retry after ", "Повторная попытка через "},
            {"VPN failed closed: ", "VPN остановлен с блокировкой трафика: "},
            {"Encrypted remote session verified via ", "Зашифрованная сессия проверена через "},
            {"Import error: ", "Ошибка импорта: "},
            {"Imported: ", "Импортировано: "},
            {"Saved: ", "Сохранено: "},
            {"MBox core exited: ", "Ядро MBox завершилось: "},
            {"Subscription server returned HTTP ", "Сервер подписки вернул HTTP "},
            {"Open profiles and subscriptions", "Открыть профили и подписки"},
            {"Invalid QUIC certificate", "Некорректный сертификат QUIC"},
            {"QUIC requires an IPv4 address", "QUIC требует IPv4 адрес"},
            {"Invalid QUIC IPv4 address", "Некорректный QUIC IPv4 адрес"},
            {"Invalid QUIC TLS DNS name", "Некорректное TLS DNS-имя QUIC"},
            {"VPN network lookup", "Поиск сети VPN"},
            {"UDP socket / VPN bind", "Привязка UDP-сокета к VPN"},
            {"UDP send", "Отправка UDP"},
            {"UDP receive", "Приём UDP"},
            {"STUN response validation", "Проверка ответа STUN"},
            {"QUIC requires a numeric IPv4 endpoint", "QUIC требует цифровой IPv4 endpoint"},
            {"Invalid QUIC endpoint", "Некорректный QUIC endpoint"},
            {"Invalid transport.url", "Некорректный transport.url"},
            {"QUIC endpoint is too long", "Слишком длинный QUIC endpoint"},
        };
        for (String[] entry : entries) RU.put(entry[0], entry[1]);
    }

    static boolean russian(Context c) {
        String selected = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getString(KEY, "system");
        if ("ru".equals(selected)) return true;
        if ("en".equals(selected)) return false;
        Locale device = c.getResources().getConfiguration().getLocales().get(0);
        return "ru".equalsIgnoreCase(device.getLanguage());
    }

    static String selection(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getString(KEY, "system");
    }

    static boolean set(Context c, String code) {
        if (!"system".equals(code) && !"ru".equals(code) && !"en".equals(code))
            throw new IllegalArgumentException("Unsupported language");
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit().putString(KEY, code).commit();
    }

    static String text(Context c, String english) {
        if (!russian(c)) return english;
        String translated = RU.get(english);
        return translated == null ? english : translated;
    }

    static String text(Context c, String english, String russian) {
        return russian(c) ? russian : english;
    }

    /** Translate generated display messages, not stored values, protocol codes or logs. */
    static String message(Context c, String value) {
        if (value == null || value.isEmpty()) return "";
        boolean ru = russian(c);
        String exact = RU.get(value);
        if (exact != null) return ru ? exact : value;
        if (!ru) {
            for (Map.Entry<String, String> entry : RU.entrySet()) {
                if (entry.getValue().equals(value)) return entry.getKey();
            }
        }
        if (value.startsWith("MBox core завершился: "))
            return text(c, "MBox core exited: ") + value.substring("MBox core завершился: ".length());
        if (value.startsWith("Сервер подписки вернул HTTP "))
            return text(c, "Subscription server returned HTTP ") + value.substring("Сервер подписки вернул HTTP ".length());
        for (String prefix : new String[]{"Connected via ", "Retry after ",
                "VPN failed closed: ", "Encrypted remote session verified via ", "Import error: "}) {
            if (!value.startsWith(prefix)) continue;
            String detail = value.substring(prefix.length());
            if (prefix.equals("VPN failed closed: ") || prefix.equals("Import error: "))
                detail = message(c, detail);
            if (ru && prefix.equals("Retry after "))
                detail = detail.replace(" ms", " мс").replace(" s", " с");
            return text(c, prefix) + detail;
        }
        if (ru && value.startsWith("UDP PASS via VPN: STUN mapped IP ")) {
            return value.replace("UDP PASS via VPN: STUN mapped IP ", "UDP через VPN: успешно, внешний IP по STUN ")
                    .replace(" ms. Confirm this IP matches the expected exit.", " мс. Сверьте этот IP с ожидаемым выходом.");
        }
        if (ru && value.startsWith("UDP LAB failed (no fallback) at ")) {
            String detail = value.substring("UDP LAB failed (no fallback) at ".length());
            int separator = detail.indexOf(": ");
            if (separator >= 0) return "UDP LAB: ошибка (без резервного маршрута), этап: "
                    + text(c, detail.substring(0, separator)) + detail.substring(separator);
        }
        return value; // Preserve unknown technical errors verbatim.
    }

    /** Translate the fixed labels of the native statistics, preserving counter/code values. */
    static String coreStatistics(Context c, String value) {
        if (!russian(c)) return value;
        String[] lines = value.split("\n", -1);
        String[] prefixes = {"Core build: ", "TCP queued UP / DOWN bytes: ",
                "UDP local input / queued DOWN packets: ", "UDP local input / queued DOWN bytes: ",
                "TCP streams / UDP flows: ", "Core sample age: ", "Last core fatal event: "};
        for (int i = 0; i < lines.length; i++) {
            if (lines[i].equals("No core sample yet")) { lines[i] = text(c, lines[i]); continue; }
            for (String prefix : prefixes) {
                if (lines[i].startsWith(prefix)) {
                    String tail = lines[i].substring(prefix.length());
                    if (prefix.equals("Core sample age: ") && tail.endsWith(" s"))
                        tail = tail.substring(0, tail.length() - 2) + " с";
                    lines[i] = text(c, prefix) + tail;
                    break;
                }
            }
        }
        return String.join("\n", lines);
    }

    private UiLanguage() {}
}
