package io.mbox.android;

import android.content.Context;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.nio.file.AtomicMoveNotSupportedException;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Several independently refreshable MBox subscriptions, each containing
 * multiple named endpoints. URL, PSKs and profile payloads are encrypted by
 * Android Keystore, not stored in SharedPreferences or Android backups.
 *
 * beta.4.2 legacy files are used in-place as subscription "legacy".
 * Keeping them in place avoids a fragile data migration on upgrade.
 */
final class SubscriptionStore {
    static final int MAX_BYTES = 60 * 1024;
    static final int MAX_SUBSCRIPTIONS = 12;
    private static final String PREFS = "mbox-subscription";
    private static final String ACTIVE = "active-subscription";
    private static final String OLD_ENDPOINT = "selected-id";
    private static final String URL = "subscription.url.enc";
    private static final String BUNDLE = "subscription.bundle.enc";
    private static final String LEGACY = "legacy";
    private static final String DIRECT_FILE = "direct.mbox.enc";
    private static final SecureRandom RANDOM = new SecureRandom();

    private SubscriptionStore() {}

    static File directory(Context c) { return new File(c.getFilesDir(), "subscriptions"); }
    private static File itemDir(Context c, String id) {
        if (!validId(id)) throw new IllegalArgumentException("Invalid subscription ID");
        return LEGACY.equals(id) ? directory(c) : new File(new File(directory(c), "items"), id);
    }
    private static boolean validId(String id) {
        return LEGACY.equals(id) || (id != null && id.matches("[0-9a-f]{32}"));
    }
    private static File urlFile(Context c, String id) { return new File(itemDir(c, id), URL); }
    private static File bundleFile(Context c, String id) { return new File(itemDir(c, id), BUNDLE); }
    private static android.content.SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }
    private static String endpointPref(String id) { return LEGACY.equals(id) ? OLD_ENDPOINT : "endpoint-" + id; }

    static List<String> ids(Context c) {
        ArrayList<String> found = new ArrayList<>();
        if (urlFile(c, LEGACY).isFile() && bundleFile(c, LEGACY).isFile()) found.add(LEGACY);
        File folder = new File(directory(c), "items");
        File[] children = folder.listFiles();
        if (children != null) for (File f : children) {
            if (f.isDirectory() && !Files.isSymbolicLink(f.toPath()) &&
                    validId(f.getName()) && urlFile(c, f.getName()).isFile() &&
                    bundleFile(c, f.getName()).isFile()) found.add(f.getName());
        }
        Collections.sort(found);
        return found;
    }
    static boolean isConfigured(Context c) { return !ids(c).isEmpty(); }
    static String activeId(Context c) {
        String id = prefs(c).getString(ACTIVE, "");
        if (id == null || !ids(c).contains(id)) return "";
        return id;
    }
    private static String selectedEndpoint(Context c, String id) {
        return prefs(c).getString(endpointPref(id), "");
    }

    static boolean looksLikeSubscription(String value) {
        if (value == null || value.length() > 2048) return false;
        try {
            java.net.URI uri = new java.net.URI(value.trim());
            if (!"https".equalsIgnoreCase(uri.getScheme()) || uri.getHost() == null ||
                    uri.getRawUserInfo() != null || uri.getRawFragment() != null ||
                    uri.getRawQuery() != null || uri.getPort() > 65535 ||
                    uri.getPort() == 0) return false;
            return uri.getRawPath() != null && uri.getRawPath().matches("(?:/[A-Za-z0-9_-]{1,64}){1,8}/[A-Za-z0-9_-]{42,48}");
        } catch (Exception ignored) { return false; }
    }

    private static String getUrl(Context c, String id) throws Exception {
        try { return CredentialVault.decryptFromFile(urlFile(c, id)); }
        catch (Exception e) { throw failure(c,Stage.CACHE,e); }
    }
    private static JSONObject cached(Context c, String id) throws Exception {
        JSONObject doc = new JSONObject(CredentialVault.decryptFromFile(bundleFile(c, id)));
        return validate(c,doc,false);
    }
    static final class Denied extends Exception {
        final boolean trafficLimit;
        Denied(String reason) { this(reason,false); }
        Denied(String reason, boolean trafficLimit) { super(reason); this.trafficLimit=trafficLimit; }
    }
    // Never include a URL, response text, account, profile ID or exception message in the journal.
    private enum Stage {
        LINK("Check the subscription link.", "Проверьте ссылку подписки."),
        CACHE("Cannot read saved subscriptions.", "Не удалось прочитать сохранённые подписки."),
        REQUEST("Cannot reach the subscription service.", "Не удалось связаться с сервисом подписок."),
        READ("Cannot read the server response.", "Не удалось прочитать ответ сервера."),
        JSON("Expected a JSON subscription.", "Сервер не вернул подписку в формате JSON."),
        VALIDATE("Invalid subscription or profile.", "Подписка или один из профилей не прошли проверку."),
        IDENTITY("The subscription identity check failed.", "Не удалось подтвердить прежнего пользователя и сервер."),
        SAVE("Cannot save the subscription.", "Не удалось сохранить подписку."),
        APPLY("Cannot apply the profile. Check the selected location.", "Не удалось применить профиль. Проверьте выбранную локацию.");
        final String en, ru;
        Stage(String en, String ru) { this.en=en; this.ru=ru; }
    }
    static final class Failure extends Exception {
        Failure(String message) { super(message); }
    }
    private static final class InvalidBundle extends Exception {
        final String code;
        InvalidBundle(String code, String message) { super(message); this.code=code; }
    }
    static String category(Exception e) {
        if (e instanceof InvalidBundle) return ((InvalidBundle)e).code;
        if (e instanceof java.net.UnknownHostException) return "DNS";
        if (e instanceof java.net.SocketTimeoutException) return "TIMEOUT";
        if (e instanceof javax.net.ssl.SSLException) return "TLS";
        if (e instanceof java.net.ConnectException) return "CONNECT";
        if (e instanceof java.security.cert.CertificateException) return "CERTIFICATE";
        if (e instanceof java.security.GeneralSecurityException) return "KEYSTORE";
        if (e instanceof org.json.JSONException) return "JSON";
        if (e instanceof java.io.IOException) return "IO";
        return "FAILED";
    }
    private static Failure failure(Context c, Stage stage, String code) {
        String label = "SUB_" + stage.name() + "_" + code;
        MBoxEventLog.event(c, label);
        return new Failure(UiLanguage.text(c, stage.en, stage.ru) + " (" + label + ")");
    }
    private static Exception failure(Context c, Stage stage, Exception e) {
        if (e instanceof Failure || e instanceof Denied) return e;
        return failure(c,stage,stage == Stage.JSON ? "INVALID" : category(e));
    }
    private static String hash(String value) throws Exception {
        byte[] digest = java.security.MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8));
        StringBuilder text = new StringBuilder(64);
        for (byte b : digest) text.append(String.format(java.util.Locale.ROOT,"%02x",b & 255));
        return text.toString();
    }
    private static Denied denied(Context c, JSONArray reasons) {
        java.util.Set<String> messages = new java.util.LinkedHashSet<>();
        boolean trafficLimit=false;
        for (int i=0; i<reasons.length(); i++) {
            switch (reasons.optString(i)) {
                case "expired": messages.add(UiLanguage.text(c,"Your subscription has expired.","Срок подписки истёк.")); break;
                case "disabled": messages.add(UiLanguage.text(c,"Subscription disabled.","Подписка отключена.")); break;
                case "period_expired": messages.add(UiLanguage.text(c,"Your access period has ended. Contact your administrator.","Период доступа завершён. Свяжитесь с администратором.")); break;
                case "traffic_limit": trafficLimit=true; messages.add(UiLanguage.text(c,"Traffic allowance used up.","Лимит трафика исчерпан.")); break;
                case "device_limit": messages.add(UiLanguage.text(c,"Device limit reached.","Лимит устройств исчерпан.")); break;
                case "device_required": messages.add(UiLanguage.text(c,"Device registration required.","Требуется регистрация устройства.")); break;
            }
        }
        if (messages.isEmpty()) messages.add(UiLanguage.text(c,"Subscription access denied.","Доступ к подписке закрыт."));
        return new Denied(android.text.TextUtils.join("\n",messages),trafficLimit);
    }
    private static String quotaKey(String id) { return "quota-refused-"+id; }
    static boolean quotaBlocked(Context c) {
        String id=activeId(c);
        return !id.isEmpty() && "yes".equals(prefs(c).getString(quotaKey(id),""));
    }
    static boolean accountBlocked(Context c) {
        String id=activeId(c);
        return !id.isEmpty() && "account".equals(prefs(c).getString(quotaKey(id),""));
    }
    static void rememberLimit(Context c, String id) {
        if (id.isEmpty() || !id.equals(activeId(c))) return;
        if (!"yes".equals(prefs(c).getString(quotaKey(id),"")))
            prefs(c).edit().putString(quotaKey(id),"account").apply();
    }
    static boolean needsAccessCheck(Context c) { return quotaBlocked(c) || accountBlocked(c); }
    static String quotaMessage(Context c) {
        return UiLanguage.text(c,"Traffic allowance used up. Refresh the profile after renewal.",
                "Лимит трафика исчерпан. После продления обновите профиль.");
    }
    private static JSONObject fetchSaved(Context c, String id, String url) throws Exception {
        try { return download(c,url,false); }
        catch (Denied e) {
            if (e.trafficLimit && !id.isEmpty()) prefs(c).edit().putString(quotaKey(id),"yes").apply();
            throw e;
        }
    }
    static Denied expired(Context c) {
        if (quotaBlocked(c)) return new Denied(quotaMessage(c),true);
        if (accountBlocked(c)) return new Denied(UiLanguage.text(c,
                "Refresh the subscription to check access.", "Обновите подписку для проверки доступа."));
        try {
            String id = activeId(c);
            if (!id.isEmpty()) {
                String date = cached(c,id).getJSONObject("account").getString("expires_at");
                if (!java.time.OffsetDateTime.parse(date).toInstant().isAfter(java.time.Instant.now()))
                    return denied(c,new JSONArray().put("expired"));
            }
        } catch (Exception ignored) { /* Older subscriptions may omit the date. */ }
        return null;
    }
    private static JSONObject download(Context c,String url,boolean activate) throws Exception {
        if (!looksLikeSubscription(url)) throw failure(c,Stage.LINK,"INVALID");
        MBoxEventLog.event(c, activate ? "SUB_ACTIVATE_POST" : "SUB_GET");
        Stage stage = Stage.REQUEST;
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(url).openConnection();
            conn.setInstanceFollowRedirects(false);
            conn.setRequestMethod(activate ? "POST" : "GET");
            conn.setRequestProperty("X-MBox-Versions","2");
            conn.setRequestProperty("X-MBox-Platform","android");
            String scope = hash(url.substring(url.lastIndexOf('/')+1));
            conn.setRequestProperty("X-MBox-Installation",hash(scope+":"+ProfileStore.installationDeviceId(c)));
            conn.setConnectTimeout(7000);
            conn.setReadTimeout(7000);
            conn.setUseCaches(false);
            conn.setRequestProperty("Accept", "application/vnd.mbox.subscription.v2+json, application/json");
            if (activate) {
                conn.setRequestProperty("X-MBox-Activate","1");
                conn.setDoOutput(true);
                conn.setFixedLengthStreamingMode(0);
                conn.getOutputStream().close();
            }
            int status = conn.getResponseCode();
            MBoxEventLog.event(c,"SUB_HTTP_" + status);
            if (status == 406) throw new Denied(UiLanguage.text(c,"Unsupported subscription format.","Формат подписки не поддерживается."));
            if (status == 503) throw new Denied(UiLanguage.text(c,"Subscription service unavailable.","Сервис подписок временно недоступен."));
            if (status != 200 && status != 403) throw failure(c,Stage.REQUEST,"HTTP_" + status);
            stage = Stage.READ;
            if (conn.getContentLength() > MAX_BYTES) throw failure(c,Stage.READ,"TOO_LARGE");
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            try (InputStream stream = status == 403 ? conn.getErrorStream() : conn.getInputStream()) {
                if (stream == null) throw new Exception("HTTP 403");
                byte[] buf = new byte[4096];
                int n;
                while ((n = stream.read(buf)) != -1) {
                    if (out.size() + n > MAX_BYTES) throw failure(c,Stage.READ,"TOO_LARGE");
                    out.write(buf, 0, n);
                }
            }
            MBoxEventLog.event(c,"SUB_READ_BYTES_" + out.size());
            stage = Stage.JSON;
            JSONObject d = new JSONObject(new String(out.toByteArray(), StandardCharsets.UTF_8));
            if (status == 403) {
                if (!"access_denied".equals(d.optString("error"))) throw new Exception("HTTP 403");
                JSONArray reasons = d.getJSONArray("reasons");
                if (!activate && reasons.length()==1 && "activate".equals(reasons.optString(0))) {
                    conn.disconnect();
                    return download(c,url,true);
                }
                for (int i=0; i<Math.min(reasons.length(),8); i++) {
                    String reason = reasons.optString(i);
                    switch (reason) {
                        case "expired": case "disabled": case "period_expired": case "traffic_limit":
                        case "device_limit": case "device_required": case "activate":
                            MBoxEventLog.event(c, "SUB_DENIED_" + reason.toUpperCase(Locale.ROOT)); break;
                        default: MBoxEventLog.event(c,"SUB_DENIED_OTHER");
                    }
                }
                throw denied(c,reasons);
            }
            stage = Stage.VALIDATE;
            JSONObject accepted = validate(c,d,true);
            MBoxEventLog.event(c,"SUB_VALIDATED_" + accepted.getJSONArray("profiles").length());
            return accepted;
        } catch (Denied e) {
            if (stage == Stage.VALIDATE) MBoxEventLog.event(c,"SUB_UNSUPPORTED_VERSION");
            throw e;
        } catch (Exception e) {
            throw failure(c,stage,e);
        } finally { if (conn != null) conn.disconnect(); }
    }
    static JSONObject validate(Context c, JSONObject doc, boolean incoming) throws Exception {
        if (!Integer.valueOf(2).equals(doc.opt("version"))) {
            throw new Denied(UiLanguage.text(c,"Unsupported subscription format. Ask your administrator for a v2 subscription.",
                    "Формат подписки не поддерживается. Запросите у администратора подписку v2."));
        }
        // Keep only the v2 fields the client understands. Future mirror URLs
        // are neither dialled nor written to the encrypted subscription cache.
        JSONObject accepted = new JSONObject().put("version", 2);
        if (!doc.isNull("account")) {
            JSONObject account = doc.getJSONObject("account");
            String[] fields = {"expires_at", "session_limit", "device_limit", "device_used",
                    "traffic_limit_bytes", "traffic_used_bytes"};
            JSONObject known = new JSONObject(account, fields);
            Object end = account.opt("period_end");
            if (end instanceof Integer || end instanceof Long) {
                long unix = ((Number)end).longValue();
                if (unix > 0 && unix <= 253402300799L) known.put("period_end", unix);
            }
            accepted.put("account", known);
        }
        if (!doc.isNull("name")) {
            String title = ProfileStore.requiredText(doc, "name");
            accepted.put("name", title);
            if (title.codePointCount(0, title.length()) < 1 || title.codePointCount(0, title.length()) > 48 || !title.equals(title.trim()))
                throw new InvalidBundle("TITLE", "Некорректное название подписки");
            for (int j = 0; j < title.length(); j++)
                if (Character.isISOControl(title.charAt(j))) throw new InvalidBundle("TITLE", "Некорректное название подписки");
        }
        JSONArray ps = doc.getJSONArray("profiles");
        JSONArray entries = new JSONArray();
        if (ps.length() < 1 || ps.length() > 12) throw new InvalidBundle("COUNT", "Недопустимое число точек входа");
        String client = null, psk = null, server = null;
        ArrayList<String> ids = new ArrayList<>();
        for (int i = 0; i < ps.length(); i++) {
            JSONObject p = ps.getJSONObject(i);
            String eid = ProfileStore.requiredText(p, "id");
            if (!eid.matches("[A-Za-z0-9_-]{1,32}") || ids.contains(eid))
                throw new InvalidBundle("PROFILE_ID", "Повторяющийся ID точки входа");
            ids.add(eid);
            String link = ProfileStore.requiredText(p, "link");
            ProfileStore.Candidate candidate;
            try { candidate = ProfileStore.parseLink(link); }
            catch (Exception e) {
                if (!incoming) throw e;
                throw new InvalidBundle("PROFILE_" + (i+1) + "_" + category(e), "Invalid profile");
            }
            if (incoming && candidate.egressId.isEmpty())
                throw new InvalidBundle("NO_ROUTE", "Отсутствует egress_id в профиле подписки");
            JSONObject entry = new JSONObject().put("id", eid).put("link", link);
            if (!p.isNull("name")) entry.put("name", ProfileStore.optionalText(p, "name", ""));
            entries.put(entry);
            if (candidate.requiresDangerousConsent())
                throw new InvalidBundle("UNSAFE", "Небезопасные диагностические настройки в подписке");
            if (client == null) {
                client = candidate.clientId;
                psk = candidate.psk;
                server = candidate.serverPublicKey;
            } else if (!client.equals(candidate.clientId) || !psk.equals(candidate.psk)
                    || !server.equals(candidate.serverPublicKey)) {
                throw new InvalidBundle("MIXED_IDENTITY", "Входы подписки принадлежат разным пользователям или серверам");
            }
        }
        return accepted.put("profiles", entries);
    }

    private static void writeEncrypted(File destination, String plaintext) throws Exception {
        File dir = destination.getParentFile();
        if (!dir.isDirectory() && !dir.mkdirs()) throw new Exception("Не удалось создать каталог подписки");
        File temp = File.createTempFile(".mbox-", ".tmp", dir);
        boolean complete = false;
        try {
            CredentialVault.encryptToFile(temp, plaintext);
            try {
                Files.move(temp.toPath(), destination.toPath(), StandardCopyOption.REPLACE_EXISTING,
                        StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException e) {
                throw new Exception("Нет атомарной замены для защищённой подписки", e);
            }
            complete = true;
        } finally { if (!complete) temp.delete(); }
    }
    private static void save(Context c, String id, String url, JSONObject doc) throws Exception {
        // Commit the payload first, then its URL. Existing profiles stay usable
        // if a download or validation fails. No plaintext subscription on disk.
        try {
            writeEncrypted(bundleFile(c,id), doc.toString());
            writeEncrypted(urlFile(c,id), url);
            prefs(c).edit().remove(quotaKey(id)).apply();
            MBoxEventLog.event(c,"SUB_SAVED");
        } catch (Exception e) { throw failure(c,Stage.SAVE,e); }
    }
    private static String randomId(Context c) {
        for (int i = 0; i < 8; i++) {
            byte[] b = new byte[16]; RANDOM.nextBytes(b);
            StringBuilder s = new StringBuilder(32);
            for (byte v : b) s.append(String.format(Locale.ROOT, "%02x", v & 0xff));
            if (!itemDir(c, s.toString()).exists()) return s.toString();
        }
        throw new IllegalStateException("No unique subscription ID");
    }
    /** Return existing subscription ID when the URL was imported previously. */
    static String importUrl(Context c, String url) throws Exception {
        MBoxEventLog.event(c,"SUB_IMPORT");
        String trimmed = url == null ? "" : url.trim();
        if (!looksLikeSubscription(trimmed)) throw failure(c,Stage.LINK,"INVALID");
        String existing = "";
        for (String id : ids(c)) if (trimmed.equals(getUrl(c,id))) { existing = id; break; }
        if (existing.isEmpty() && ids(c).size() >= MAX_SUBSCRIPTIONS) {
            MBoxEventLog.event(c,"SUB_LOCAL_LIMIT");
            throw new Failure(UiLanguage.text(c,"Maximum of 12 subscriptions.","Максимум 12 подписок."));
        }
        JSONObject doc = existing.isEmpty() ? download(c,trimmed,false) : fetchSaved(c,existing,trimmed); // Authenticate/validate before touching storage.
        if (!existing.isEmpty()) {
            checkIdentity(c, existing, doc);
            save(c,existing,trimmed,doc);
            return existing;
        }
        String id;
        try { id = randomId(c); }
        catch (RuntimeException e) { throw failure(c,Stage.SAVE,e); }
        save(c,id,trimmed,doc);
        return id;
    }
    private static void checkIdentity(Context c, String id, JSONObject newDoc) throws Exception {
        try {
            JSONArray oldPs = cached(c,id).getJSONArray("profiles");
            JSONArray newPs = newDoc.getJSONArray("profiles");
            ProfileStore.Candidate old = ProfileStore.parseLink(oldPs.getJSONObject(0).getString("link"));
            ProfileStore.Candidate current = ProfileStore.parseLink(newPs.getJSONObject(0).getString("link"));
            if (!old.clientId.equals(current.clientId) || !old.serverPublicKey.equals(current.serverPublicKey)) {
                MBoxEventLog.event(c,"SUB_IDENTITY_CHANGED");
                throw new Failure(UiLanguage.text(c,"User or server changed. Verify the subscription before reimporting.",
                        "Изменился пользователь или сервер. Проверьте подписку перед повторным импортом."));
            }
            MBoxEventLog.event(c,"SUB_IDENTITY_OK");
        } catch (Exception e) { throw failure(c,Stage.IDENTITY,e); }
    }
    static void refreshOneForUi(Context c, String id) throws Exception {
        refreshOne(c, id);
    }
    private static void refreshOne(Context c, String id) throws Exception {
        MBoxEventLog.event(c,"SUB_REFRESH");
        String url = getUrl(c,id);
        JSONObject doc = fetchSaved(c,id,url);
        checkIdentity(c,id,doc);
        save(c,id,url,doc);
    }
    /** Returns updated/failed counts. A failed item retains its cached copy. */
    static int[] refreshAll(Context c) throws Exception {
        int ok = 0, errors = 0; Denied refusal = null;
        for (String id : ids(c)) {
            try { refreshOne(c,id);ok++; }
            catch (Exception exc) { errors++; if (exc instanceof Denied && (refusal == null || id.equals(activeId(c)))) refusal=(Denied)exc; }
        }
        MBoxEventLog.event(c,"SUB_REFRESH_ALL_OK_" + ok + "_FAILED_" + errors);
        if (refusal != null) throw refusal;
        return new int[]{ok,errors};
    }
    static void refresh(Context c) throws Exception { // compatibility with beta.4.2
        String id = activeId(c);
        if (!id.isEmpty()) refreshOne(c,id);
        else if (!ids(c).isEmpty()) refreshOne(c,ids(c).get(0));
        else throw new Exception("Нет подписок");
    }

    static String[] subscriptionLabels(Context c) throws Exception {
        List<String> list = ids(c);
        String[] labels = new String[list.size()];
        for (int i = 0; i < list.size(); i++) labels[i] = subscriptionLabel(c,list.get(i));
        return labels;
    }
    static String subscriptionLabel(Context c, String id) throws Exception {
        return subscriptionLabel(c, id, true);
    }
    static String subscriptionLabel(Context c, String id, boolean selectedMarker) throws Exception {
        JSONObject doc = cached(c,id);
        JSONArray ps = doc.getJSONArray("profiles");
        ProfileStore.Candidate candidate = ProfileStore.parseLink(ps.getJSONObject(0).getString("link"));
        String prefix = selectedMarker && id.equals(activeId(c)) ? ProfilePickerLabels.SELECTED : "";
        String name = doc.optString("name", candidate.name);
        if (name.isEmpty()) name = candidate.name;
        if (name.codePointCount(0, name.length()) > 50) name = name.substring(0, name.offsetByCodePoints(0, 50));
        return prefix + ProfileFlag.label(name) + UiLanguage.text(c,
                " · " + ps.length() + " connections", " · " + ps.length() + " подключений");
    }
    static String[] labels(Context c, String id) throws Exception {
        JSONArray ps = cached(c,id).getJSONArray("profiles");
        String[] labels = new String[ps.length()];
        for (int i = 0; i < labels.length; i++) {
            JSONObject p = ps.getJSONObject(i);
            String name = p.optString("name", "Вход " + (i + 1));
            if (name.isEmpty()) name = "Вход " + (i + 1);
            labels[i] = (id.equals(activeId(c)) && p.getString("id").equals(selectedEndpoint(c,id))
                    ? ProfilePickerLabels.SELECTED : "") + ProfileFlag.label(name);
        }
        return labels;
    }
    static final class ProbeEntry {
        final String label;
        final ProfileStore.Candidate candidate;
        ProbeEntry(String label, ProfileStore.Candidate candidate) { this.label=label; this.candidate=candidate; }
    }
    static List<ProbeEntry> probeEntries(Context c,String id) throws Exception {
        JSONArray ps=cached(c,id).getJSONArray("profiles");
        ArrayList<ProbeEntry> entries=new ArrayList<>();
        for(int i=0;i<ps.length();i++) {
            JSONObject p=ps.getJSONObject(i);
            ProfileStore.Candidate candidate=ProfileStore.parseLink(p.getString("link"));
            entries.add(new ProbeEntry(ProfileFlag.label(p.optString("name",candidate.name)),candidate));
        }
        return entries;
    }
    /** Activate selected endpoint by generating the same runtime config as mbox://. */
    static void selectEndpoint(Context c, String id, int index) throws Exception {
        JSONArray ps = cached(c,id).getJSONArray("profiles");
        if (index < 0 || index >= ps.length()) throw new Exception("Нет такого входа");
        JSONObject entry = ps.getJSONObject(index);
        ProfileStore.Candidate candidate = ProfileStore.parseLink(entry.getString("link"));
        if (candidate.requiresDangerousConsent()) throw new Exception("Небезопасный профиль");
        ProfileStore.commitCandidate(c,candidate);
        if (!prefs(c).edit().putString(endpointPref(id),entry.getString("id"))
                .putString(ACTIVE,id).commit()) throw failure(c,Stage.APPLY,"PREFERENCES");
    }
    static void activate(Context c, String id) throws Exception {
        try {
            JSONArray ps = cached(c,id).getJSONArray("profiles");
            String selected = selectedEndpoint(c,id);
            int index = selected.isEmpty() ? 0 : -1;
            for (int i = 0; i < ps.length(); i++)
                if (ps.getJSONObject(i).getString("id").equals(selected)) { index = i; break; }
            // Never silently switch countries if a previously selected exit vanished.
            if (index < 0) MBoxEventLog.event(c,"SUB_SELECTED_MISSING");
            if (index < 0) throw new Exception("Выбранное подключение недоступно. Выберите его вручную.");
            selectEndpoint(c,id,index);
            MBoxEventLog.event(c,"SUB_APPLIED");
        } catch (Exception e) { throw failure(c,Stage.APPLY,e); }
    }
    static void applySelected(Context c) throws Exception {
        String id = activeId(c);
        if (!id.isEmpty()) activate(c,id); // Direct-imported profile stays active otherwise.
    }
    static void saveDirect(Context c, String raw) throws Exception {
        String link = ProfileStore.extractProvisioningLink(raw);
        ProfileStore.parseLink(link); // Never persist an unverified import.
        writeEncrypted(new File(directory(c),DIRECT_FILE), link);
        deactivate(c);
    }
    static boolean hasDirect(Context c) { return new File(directory(c),DIRECT_FILE).isFile(); }
    // Read only for first-time catalog migration; caller must encrypt immediately.
    static String readDirectForMigration(Context c) throws Exception {
        return CredentialVault.decryptFromFile(new File(directory(c), DIRECT_FILE));
    }
    static void activateDirect(Context c) throws Exception {
        String link = CredentialVault.decryptFromFile(new File(directory(c),DIRECT_FILE));
        ProfileStore.Candidate candidate = ProfileStore.parseLink(link);
        ProfileStore.commitCandidate(c,candidate);
        deactivate(c);
    }
    /** Remove only the encrypted saved direct link, never any subscription token. */
    static void deleteSavedDirect(Context c) throws Exception {
        File file = new File(directory(c), DIRECT_FILE);
        if (file.exists() && !file.delete())
            throw new java.io.IOException("Cannot delete saved direct profile");
    }

    static void deactivate(Context c) { prefs(c).edit().remove(ACTIVE).commit(); }
    static void clear(Context c) { deactivate(c); } // no deletion on direct import

    static void remove(Context c, String id) throws Exception {
        if (!ids(c).contains(id)) throw new Exception("Подписка не найдена");
        // A removed subscription cannot remain an implicitly runnable direct profile.
        // The caller only permits removal while the VPN is stopped.
        boolean wasActive = id.equals(activeId(c));
        // Clear runnable credentials before the cached subscription disappears.
        // If file removal fails, the user may explicitly re-select the saved item.
        if (wasActive) {
            ProfileStore.deleteActiveProfile(c);
            deactivate(c);
        }
        File url = urlFile(c,id), bundle = bundleFile(c,id);
        if (!url.delete() || !bundle.delete()) throw new Exception("Не удалось удалить локальную подписку");
        if (!LEGACY.equals(id)) itemDir(c,id).delete();
        prefs(c).edit().remove(endpointPref(id)).remove(quotaKey(id)).apply();
    }
    // MBOX_BETA5_HOME_BRAND_HIERARCHY: subscription title > exit profile > account limits.
    static CharSequence homeHeading(Context c, String profileLine) {
        String id = activeId(c);
        if (id.isEmpty()) return profileLine; // Direct profile, no subscription provider.
        try {
            String name = cached(c,id).optString("name", "");
            if (name.isEmpty()) return profileLine; // Older, unnamed subscriptions.
            android.text.SpannableString label = new android.text.SpannableString(name + "\n" + profileLine);
            int flags = android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE;
            label.setSpan(new android.text.style.RelativeSizeSpan(1.8f), 0, name.length(), flags);
            label.setSpan(new android.text.style.StyleSpan(android.graphics.Typeface.BOLD), 0, name.length(), flags);
            label.setSpan(new android.text.style.ForegroundColorSpan(c.getColor(R.color.mbox_text)),
                    0, name.length(), flags);
            return label;
        } catch (Exception ignored) {
            return profileLine; // A corrupt cache cannot break HOME.
        }
    }

    static String summary(Context c) {
        List<String> list = ids(c);
        if (list.isEmpty()) return "";
        int count = list.size();
        String countEn = count + (count == 1 ? " subscription" : " subscriptions");
        String countRu = count + (count == 1 ? " подписка" : count < 5 ? " подписки" : " подписок");
        String id = activeId(c);
        if (id.isEmpty()) return UiLanguage.text(c,
                countEn + " · direct profile active",
                countRu + " · активен прямой профиль");
        if (quotaBlocked(c)) return quotaMessage(c);
        if (accountBlocked(c)) return UiLanguage.text(c, "Limits need verification", "Лимиты требуют проверки");
        try {
            JSONObject account = cached(c,id).optJSONObject("account");
            if (account == null) return UiLanguage.text(c,
                    countEn + " · active selected",
                    countRu + " · активная выбрана");
            String expires = account.isNull("expires_at") ? "" : account.optString("expires_at", "");
            String usage = "";
            if (account.optInt("device_limit") > 0) usage += UiLanguage.text(c," · devices "," · устройств ")
                    + account.optInt("device_used") + "/" + account.optInt("device_limit");
            if (account.optLong("traffic_limit_bytes") > 0) usage += UiLanguage.text(c," · traffic "," · трафик ")
                    + android.text.format.Formatter.formatShortFileSize(c,account.optLong("traffic_used_bytes")) + "/"
                    + android.text.format.Formatter.formatShortFileSize(c,account.optLong("traffic_limit_bytes"));
            long periodEnd = account.optLong("period_end");
            if (periodEnd > 0) {
                java.time.format.DateTimeFormatter format = java.time.format.DateTimeFormatter
                        .ofPattern("dd.MM.yyyy HH:mm", java.util.Locale.ROOT)
                        .withZone(java.time.ZoneId.systemDefault());
                usage += UiLanguage.text(c, " · period ends ", " · период до ")
                        + format.format(java.time.Instant.ofEpochSecond(periodEnd));
            }
            int sessions = account.optInt("session_limit",0);
            String limitEn = sessions == -1 ? "∞" : sessions == 0 ? "default" : String.valueOf(sessions);
            String limitRu = sessions == -1 ? "∞" : sessions == 0 ? "по умолчанию" : String.valueOf(sessions);
            return UiLanguage.text(c,
                    countEn + " · sessions: " + limitEn + " · until " + (expires.isEmpty() ? "∞" : expires),
                    countRu + " · сессии: " + limitRu + " · до " + (expires.isEmpty() ? "∞" : expires)) + usage;
        } catch(Exception ignored) {
            return UiLanguage.text(c, countEn, countRu);
        }
    }
}
