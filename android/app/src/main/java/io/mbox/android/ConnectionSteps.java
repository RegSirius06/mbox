package io.mbox.android;

import java.util.ArrayDeque;
import java.util.Locale;

/** Volatile UI history. Never retain arbitrary log messages or raw errors. */
final class ConnectionSteps {
    private static final ArrayDeque<ConnectionSteps> recent = new ArrayDeque<>();
    enum Result { STEP, OK, ERROR }
    private static long started = -1;
    private final long at;
    final Result result;
    final long elapsed;
    private final String en, ru;

    private ConnectionSteps(long at, String en, String ru, Result result) {
        this.result = result;
        this.elapsed = at - started;
        this.at = at;
        this.en = en;
        this.ru = ru;
    }

    static synchronized void reset() { recent.clear(); started = -1; }

    static volatile Runnable changed;

    static void transport(String code, MBoxVpnService.State state, long now) {
        if (state == MBoxVpnService.State.CONNECTING || state == MBoxVpnService.State.VERIFYING
                || state == MBoxVpnService.State.RECOVERING) record(code, now);
    }

    static void record(String code, long now) {
        switch (code) {
            case "Preparing protected VPN interface and HEV…": add(now, "Preparing VPN interface", "Подготовка VPN"); break;
            case "Checking imported MBox profile…": add(now, "Checking profile", "Проверка профиля"); break;
            case "Preparing protected carriers…": add(now, "Selecting transport", "Выбор транспорта"); break;
            case "Preparing protected carrier gateways…": add(now, "Starting gateways", "Запуск шлюзов"); break;
            case "Refreshing protected carrier gateways…": add(now, "Restarting gateways", "Перезапуск шлюзов"); break;
            case "Local transport ready; preparing encrypted MBox session…": add(now, "Local transport ready", "Локальный транспорт готов", Result.OK); break;
            case "Starting MBox core and remote authentication…": add(now, "Contacting server", "Связь с сервером"); break;
            case "Remote MBox session opened; checking Noise…": add(now, "Checking Noise", "Проверка Noise"); break;
            case "Noise authenticated; starting local SOCKS…": add(now, "Starting local SOCKS", "Запуск SOCKS"); break;
            case "Local SOCKS ready; verifying remote heartbeat…": add(now, "Checking heartbeat", "Проверка связи"); break;
            case "Checking authenticated remote response…": add(now, "Checking server reply", "Проверка ответа сервера"); break;
            case "Physical network lost; waiting for reconnection…":
            case "Waiting for physical Wi-Fi/mobile network…": add(now, "Waiting for network", "Ожидание сети"); break;
            case "Physical network changed; renewing MBox session…": add(now, "Network changed", "Смена сети"); break;
            case "Physical network available; selecting transport…": add(now, "Network available", "Сеть доступна"); break;
            case "Recovery deferred while screen is off": add(now, "Waiting for screen wake", "Ожидание включения экрана"); break;
            case "Waiting for traffic or wake…": add(now, "Waiting for traffic", "Ожидание трафика"); break;
            case "Recovering authenticated MBox session…": add(now, "Restoring session", "Восстановление сессии"); break;
            case "MBD3 recovering authenticated carrier…": add(now, "Restoring transport", "Восстановление транспорта"); break;
            case "MBD3 resume budget exhausted; restarting session…": add(now, "Starting new session", "Создание новой сессии", Result.ERROR); break;
            case "Core exited; restarting transport…": add(now, "Restarting core", "Перезапуск ядра"); break;
            case "Connection failed; replacing transport session…": add(now, "Connection failed", "Ошибка подключения", Result.ERROR); break;
            case "Switching MBox profile…":
            case "Switching authenticated profile…": add(now, "Switching profile", "Смена профиля"); break;
            case "ACCOUNT_LIMIT": add(now, "Account restricted", "Доступ ограничен", Result.ERROR); break;
            case "RETRY_PAUSED": add(now, "Retries paused", "Повторные попытки остановлены", Result.ERROR); break;
            case "CORE_HTTP_OPEN_503": add(now, "Session unavailable (HTTP 503)", "Сессия недоступна (HTTP 503)", Result.ERROR); break;
            case "CORE_HTTP_OPEN_TIMEOUT": add(now, "Session timed out", "Сервер не ответил при открытии сессии", Result.ERROR); break;
            case "MBD3_APTCP_BOUND": add(now, "APTCP ready", "APTCP готов", Result.OK); break;
            case "MBD3_PREFLIGHT_DEADLINE": add(now, "Server check timed out", "Сервер не ответил вовремя", Result.ERROR); break;
            case "MBD3_CARRIER_RESUMED": add(now, "Transport restored", "Транспорт восстановлен", Result.OK); break;
            case "QUIC_HANDSHAKE_SECOND_SOCKET": add(now, "QUIC · second socket", "QUIC · второй сокет"); break;
            case "QUIC_HANDSHAKE_PRIMARY_OK":
            case "QUIC_HANDSHAKE_SMALL_OK": add(now, "QUIC handshake OK", "Соединение QUIC готово", Result.OK); break;
            case "QUIC_HANDSHAKE_FAILED": add(now, "QUIC handshake failed", "Ошибка соединения QUIC", Result.ERROR); break;
            default:
                String path = code.endsWith("QUIC") ? "QUIC" : code.endsWith("HTTPS") ? "HTTPS" : "";
                if (path.isEmpty()) return;
                switch (code.substring(0, code.length() - path.length())) {
                    case "MBD3_PREFLIGHT_HTTP_404_": add(now, path + " · server check: HTTP 404", path + " · проверка сервера: HTTP 404", Result.ERROR); break;
                    case "MBD3_PREFLIGHT_HTTP_502_": add(now, path + " · gateway error: HTTP 502", path + " · ошибка шлюза: HTTP 502", Result.ERROR); break;
                    case "MBD3_PREFLIGHT_OK_": add(now, path + " · probe OK", path + " · проверка пройдена", Result.OK); break;
                    case "MBD3_PREFLIGHT_FAILED_": add(now, path + " · probe failed", path + " · сбой проверки", Result.ERROR); break;
                    case "MBD3_OPEN_OK_": add(now, path + " · session opened", path + " · сессия открыта", Result.OK); break;
                    case "MBD3_OPEN_FAILED_": add(now, path + " · open failed", path + " · сбой открытия", Result.ERROR); break;
                    case "MBD3_RESUME_OK_": add(now, path + " · resume accepted", path + " · сессия принята", Result.OK); break;
                    case "MBD3_RESUME_FAILED_": add(now, path + " · resume failed", path + " · сбой восстановления", Result.ERROR); break;
                    case "Encrypted remote session verified via ": add(now, "Connected via " + path, "Подключено через " + path, Result.OK); break;
                }
        }
    }

    private static void add(long now, String en, String ru) { add(now, en, ru, Result.STEP); }

    private static synchronized void add(long now, String en, String ru, Result result) {
        if (started < 0) started = now;
        if (!recent.isEmpty() && recent.getLast().en.equals(en)) return;
        if (recent.size() == 32) recent.removeFirst();
        recent.addLast(new ConnectionSteps(recent.isEmpty() ? now : Math.max(now, recent.getLast().at), en, ru, result));
        Runnable listener = changed;
        if (listener != null) listener.run();
    }

    static synchronized String latest(boolean russian, String fallback) {
        ConnectionSteps last = recent.peekLast();
        return last == null ? fallback : russian ? last.ru : last.en;
    }

    static synchronized ConnectionSteps[] history() {
        return recent.toArray(new ConnectionSteps[0]);
    }

    String label(boolean russian) { return russian ? ru : en; }

    String time(boolean russian) {
        if (elapsed < 1000) return elapsed + (russian ? " мс" : " ms");
        if (elapsed < 60000) {
            String n = String.format(Locale.ROOT, "%d.%02d", elapsed / 1000, elapsed % 1000 / 10);
            return russian ? n.replace('.', ',') + " с" : n + " s";
        }
        long seconds = elapsed / 1000;
        if (seconds < 3600) return seconds / 60 + (russian ? " мин " : " min ") + seconds % 60 + (russian ? " с" : " s");
        return seconds / 3600 + (russian ? " ч " : " h ") + seconds / 60 % 60 + (russian ? " мин" : " min");
    }
}
