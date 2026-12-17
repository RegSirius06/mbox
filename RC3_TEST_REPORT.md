# MBox 1.0.0-rc.3 · отчёт о проверках

Проверки проведены локально 17 декабря 2026 года относительно `36067869c7d3a4586122274f7d6f400efe8edb5e`. Изменения включают все 13 задач. Результаты реальных устройств, VPS, GitHub Actions и производственной подписи отсутствуют. Исходная проверка не заменяет [домашнюю приёмку](RC3_HOME_ACCEPTANCE.md).

> Результаты ниже относятся к исходному прогону до объединения APK. Для обновлённого кандидата заново выполните lintRelease, сборку, проверку подписи и приёмку на телефоне.

## Окружение

Linux amd64, Debian 13, Go 1.27.5 после проверки с 1.27.3, JDK 17.0.21, Gradle 9.6.0, Android SDK 36 с build-tools 36.0.0, Python 3.12 и pytest 8.4.2, Lean 4.19.0. Дистрибутив Gradle сверялся с SHA-256 wrapper. Применён локальный Gradle этой версии. В среде нет устройства и /dev/kvm. Создание AF_UNIX завершается EPERM. Тесты, использующие эти сокеты, оставлены включёнными.

## Сводка результатов

| Проверка | Фактический результат | Граница |
|---|---|---|
| Полный Python, включая компиляцию тестов Java | 501 пройден, 8 отказов, всего 509 | На исходном коммите 483 пройдены и те же 8 отказов. Списки имён отказов сравнены через diff |
| Новые test_rc3_*.py | 17 из 17 | Включают реальные локальные процессы и SQLite, имитацию Android и внешних сервисов |
| Сборка Go, go vet, go mod verify | Успех во всех 5 модулях | Для common/dgram и common/originauth повторено обычное go build ./... после отказа команды с -o и каталогом без main-пакета |
| Полные go test и go test -race | Прошли common/originauth и third_party/ptcp_go. Отказы в основном модуле, native-quic и common/dgram | 9 верхнеуровневых тестов с AF_UNIX. Нет сообщений WARNING: DATA RACE в проверенных логах. Полный race-прогон не зелёный |
| Выборочные race-тесты MBD3, RC3, Binding, Resume | Успех для client, server и common/mbd3 | Отдельный запуск с -count=1 |
| Fuzz smoke из CI | 8 из 8, по 10 секунд | Не исчерпывает пространство входов |
| Длинный тест планировщика | 3 ГиБ под race успешно | Локальная очередь клиента, без физической сети |
| Go E2E с реальным клиентским процессом и тестовым SOCKS5 | TCP и UDP прошли. Пройдены 5 минут нагрузки, модель недоверенного relay и принудительное исчерпание ключа DOWN | Контур с локальными шлюзами не стартовал из-за q.sock |
| Проверка зависимостей govulncheck | После обновления 5 из 5 модулей и обе ARM64-цели Android без обнаруженных известных уязвимостей | Покрытие Go и использованной базы. Не общий аудит JNI/Cronet, инфраструктуры или протокола |
| Android Gradle | Собраны debug, lab и оба unsigned release | JDK 17.0.21.1+2, ARM64. Задачи Gradle unit test без исходников (NO-SOURCE). Исполняемые JVM-тесты входят в pytest |
| Проверка APK | Оба варианта прошли структурную, DEX-проверку, zipalign -P 16 -c 4 и aapt | io.mbox.android, versionCode 17, versionName 1.0.0-rc.3, API 36. Production-подпись не проверена |
| Android Lint | 3 ошибки и 30 предупреждений | На чистом исходном RC2 те же три типа ошибок и 30 предупреждений. Новая несовместимость fcntlInt с API 29 исправлена |
| Lean v3.3 и Go | Проверены контрольные суммы, переносимый повтор 34 модулей, 77 отчётов об аксиомах, 24 регрессионные проверки, совпадение 14 меток | Штатный запуск на выделенной Ubuntu lab остаётся открытым |
| Скрипты и панель | bash -n, install.sh --check, py_compile изменённых файлов, node --check встроенного JS и проверка юнитов в изолированном дереве прошли | systemd-analyze verify с --recursive-errors=no для двух юнитов и calendar для расписания. Службы не запускались |
| Документы и гигиена | Проверены 44 актуальных файла, 20 исторических, размеры исходников, gofmt и git diff --check | Скрипт проверяет локальные ссылки и маркеры. Внешние ссылки не являются проверкой доступности инфраструктуры |

## Подтверждённые отказы

- Python — test_beta44_ops_tools.py::test_admin_status_checks_private_unix_socket_without_public_listener и семь AdminTest из test_mbox_admin_preview.py. Восемь ошибок PermissionError при создании AF_UNIX. Новый обработчик ротации дополнительно протестирован без сетевого слушателя через реальный do_POST с входными заголовками, проверкой сессии, CSRF, режима, часов и отбором вывода.
- Go client — TestAndroidQUICUnixReleaseRoundTrip, TestDatagramRetriesUseFreshEpochs, TestDatagramReattachUsesNewEpochWithoutNoiseReconnect, TestDesktopPrivateSOCKSOptIn, TestPrivateSOCKSOwnershipAndRecovery. Go server — TestCredentialAdminSocketReloadsOneFile. Эти шесть отказов наблюдались и на исходной ревизии.
- Native QUIC — TestDatagramHTTP3RoundTrip в случаях enabled и wrong-tls, TestProtectPacketSocketRequiresBrokerAndAck. Common/dgram — TestPrivateSocket. В дополнительных E2E с MBOX_MBD3_GATEWAYS=1 — TestMBD3HTTPIndependentSessions, создание q.sock на server/mbd3_test.go. Системное сообщение — `listen unix … socket: operation not permitted`. Нужна повторная проверка в обычном Linux. Никаких исключений для этих тестов в CI не добавлено.
- Lint — GestureBackNavigation в MainActivity, StartActivityAndCollapseDeprecated в MBoxTileService, ForegroundServicePermission для systemExempted в манифесте. Обработчик нового жеста добавлен для API 33+, старый оставлен для совместимости. Плитка использует PendingIntent с API 34 и прежний вызов на старых системах. Для VPN сохранены исходное разрешение и тип сервиса. Разрешения точного будильника не добавлялись. Предупреждения включают commit в SharedPreferences, локализацию, иконки и параметры резервирования. Правила Lint не подавлялись. На устройстве проверьте жест назад, плитку, Always-on и запуск foreground-сервиса.

## Нагрузка, ошибки и границы

TestMBD3HTTPIndependentSessions с MBOX_MBD3_E2E=1 и MBOX_MBD3_UDP=1 выполнялся с отдельными дополнительными флагами MBOX_MBD3_SOAK=1, MBOX_MBD3_HOSTILE_RELAY=1 и MBOX_MBD3_KEY_EXHAUSTION=1. В длинном прогоне за 5 минут было 1 321 раунд двух TCP-сеансов, 86 573 056 возвращённых байт и 235 UDP-обменов. Проверено освобождение одной сессии при сохранении другой. Это синтетический стенд. Не переносите его показатели на радиосеть, HEV или провайдера.

Fuzz проверил FuzzRejectTamperedControlMetadata, FuzzMBoxDatagram, FuzzHEVDatagram, FuzzSOCKSUDPWire, FuzzDownRequestMeta, FuzzControlQueryParser, FuzzMuxFrameParser и FuzzNoiseTransportRecord. В аппаратную матрицу эти прогоны не входят.

Ротация проверялась на трёх запущенных в отдельном временном каталоге тестовых процессах. Dry-run никого не завершил, небезопасные права привели к отказу, два целевых процесса завершились по SIGTERM, третий остался активным. Проверка не подключалась к REG.RU. Интервалы, SSH-ошибки, переключение режима, повторная попытка после HTTP 500 и сброс после подтверждённого деплоя моделировались локально.

## Зависимости и конфиденциальность

Первый govulncheck v1.11.0 на Go 1.27.3 сообщил о достижимых символах GO-2026-7052, GO-2026-7051, GO-2026-7049, GO-2026-7038, GO-2026-7037, GO-2026-6859 для основного модуля и о пяти предупреждениях в native-quic. Это результат анализа вызовов, применимость конкретной атаки не устанавливалась. Обновлены toolchain до go1.27.5, golang.org/x/net до v0.64.0 и связанные x/crypto до v0.60.0, x/sys до v0.50.0, x/text до v0.44.0. Повторный запуск govulncheck ./... во всех пяти модулях и govulncheck . с GOOS=android GOARCH=arm64 CGO_ENABLED=0 в client и native-quic вернул 0. go mod tidy -diff для native-quic чистый. Контрольная сумма HEV AAR совпала с файлом проекта. SHA-256 дистрибутива Gradle совпала с gradle-wrapper.properties.

Gitleaks v8.28.0 в режиме stdin --redact на подготовленной разнице не обнаружил секретов. Штатный tools/secret-scan.sh на выгруженном индексе вернул 0 и сообщил об исторических литералах схемы ссылок. Новых строк с этой схемой не добавлено. APK, локальные базы, профили, keystore, рабочие журналы, pcap и каталоги сборки не включаются в патч.

## Что не подтверждено

Не проверялись ранее не выполненные сценарии [чек-листа](RELEASE_CHECKLIST.ru.md), в том числе реальное поведение TUN и FD-пары с HEV, увеличение задержки и расхода энергии, точная UID-атрибуция при handover, работа на Samsung, обновление APK с сохранением данных и отдельными режимами VPN, фактическое отсутствие утечек, работа управляющего VPS, TLS, DATAGRAM ACL и 72 часа FastCGI. Сравнение сетевого выбора updater выполнено на JVM. Живую загрузку и запуск установщика на телефоне не имитировали. Историю GitHub Actions для RC2 не засчитывали. Результат предназначен для приёмки.
