package io.mbox.android;

import android.content.Context;

/** Decisions belong to a logical connection, not to either parallel carrier. */
final class QuotaRetry {
    static final int MAX_STARTS = 3;
    private int failedStarts;
    private boolean verified, saw404;
    private volatile boolean limited;

    boolean limited() { return limited; }
    synchronized boolean exhausted() { return failedStarts >= MAX_STARTS; }

    synchronized void reset() {
        limited = verified = false;
        networkChanged();
    }
    synchronized void networkChanged() {
        saw404 = false;
        failedStarts = 0;
    }
    synchronized boolean connected() {
        if (limited) return false;
        verified = true;
        networkChanged();
        return true;
    }

    synchronized void observe(Context context, String id, String event) {
        if ("MBD3_ACCOUNT_LIMIT".equals(event)) {
            if (!id.equals(SubscriptionStore.activeId(context))) return;
            limited = true;
            SubscriptionStore.rememberLimit(context, id);
        } else if (event.equals("MBD3_PREFLIGHT_HTTP_404_QUIC") || event.equals("MBD3_PREFLIGHT_HTTP_404_HTTPS")) {
            saw404 = true;
        }
    }

    // Called once per unsuccessful start, after both candidates have had their chance.
    synchronized void startFailed() {
        if (!verified || saw404) failedStarts = Math.min(MAX_STARTS, failedStarts + 1);
        else failedStarts = 0; // Keep ordinary recovery after a working tunnel loses the network.
        saw404 = false;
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
