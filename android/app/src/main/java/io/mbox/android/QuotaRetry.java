package io.mbox.android;

import android.content.Context;

/** Decisions belong to a logical connection, not to either parallel carrier. */
final class QuotaRetry {
    static final int MAX_STARTS = 3;
    private int failedStarts;
    private boolean invalidStart;
    private volatile boolean limited;

    boolean limited() { return limited; }
    synchronized boolean exhausted() { return failedStarts >= MAX_STARTS; }

    synchronized void reset() {
        limited = false;
        networkChanged();
    }
    synchronized void networkChanged() {
        invalidStart = false;
        failedStarts = 0;
    }
    synchronized boolean connected() {
        if (limited) return false;
        networkChanged();
        return true;
    }

    synchronized void observe(Context context, String id, String event) {
        if ("MBD3_ACCOUNT_LIMIT".equals(event)) {
            if (!id.equals(SubscriptionStore.activeId(context))) return;
            limited = true;
            SubscriptionStore.rememberLimit(context, id);
        } else if ("MBD3_PREFLIGHT_ALL_404".equals(event) || "CORE_FATAL_CONFIG".equals(event)
                || "CORE_FATAL_LISTEN".equals(event)) {
            invalidStart = true;
        }
    }

    // Count only local startup failures or a complete, consistently rejected preflight.
    // Once the core starts, ordinary network failures (including OPEN 503) use
    // the supervisor's bounded backoff, even on the first launch after Stop.
    synchronized void startFailed(boolean coreStarted) {
        failedStarts = !coreStarted || invalidStart ? Math.min(MAX_STARTS, failedStarts + 1) : 0;
        invalidStart = false;
    }

    String reason(Context c) {
        if (SubscriptionStore.quotaBlocked(c)) return SubscriptionStore.quotaMessage(c);
        if (limited || SubscriptionStore.accountBlocked(c)) return accountMessage(c);
        if (exhausted()) return checkMessage(c);
        return null;
    }

    static String accountMessage(Context c) {
        return UiLanguage.text(c, "The server restricted this account.", "Сервер ограничил доступ.");
    }
    static String checkMessage(Context c) {
        return UiLanguage.text(c, "Three connection attempts failed.", "Три попытки подключения завершились ошибкой.");
    }

    static String details(Context c, String message, boolean stopped) {
        if (message.equals(checkMessage(c))) {
            return message + UiLanguage.text(c,
                "\n\nAutomatic retries paused. Check your network and tap the arrows to try again. If the problem persists, stop VPN and refresh the profile.",
                "\n\nАвтоповтор остановлен. Проверьте сеть и нажмите на стрелки для новой попытки. Если ошибка повторится, остановите VPN и обновите профиль.");
        }
        if (!message.equals(accountMessage(c)) && !message.equals(SubscriptionStore.quotaMessage(c))) return message;
        boolean subscription = !SubscriptionStore.activeId(c).isEmpty();
        String why = message.equals(accountMessage(c))
            ? UiLanguage.text(c, "Origin refused a new data stream (account limit). It did not specify which limit was reached.",
                 "Origin отказал в открытии потока данных (account limit). Какое ограничение сработало, сервер не уточнил.")
            : UiLanguage.text(c, "The subscription service confirmed that the traffic allowance is used up (traffic_limit).",
                 "Сервис подписок подтвердил исчерпание трафика (traffic_limit).");
        String next = !subscription ? UiLanguage.text(c, "Contact the administrator or select another profile.",
                    "Обратитесь к администратору или выберите другой профиль.")
                : stopped ? UiLanguage.text(c, "Tap Check access to refresh the subscription. Then connect again.",
                    "Нажмите «Проверить доступ», чтобы обновить подписку. Затем подключитесь снова.")
                : UiLanguage.text(c, "Tap Stop, then Check access. You can also select another subscription.",
                    "Нажмите «Стоп», затем «Проверить доступ». Можно также выбрать другую подписку.");
        return why + "\n\n" + next;
    }
}
