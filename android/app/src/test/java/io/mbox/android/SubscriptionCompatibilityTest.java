package io.mbox.android;

import java.nio.charset.StandardCharsets;
import java.util.Base64;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;

import static org.junit.Assert.*;

/** No device, credentials, file I/O or HTTP calls. */
public final class SubscriptionCompatibilityTest {
    private static JSONObject profile() throws Exception {
        return new JSONObject().put("v", 1).put("client_id", "user1")
                .put("transport", new JSONObject()
                        .put("url", "https://example.invalid/site").put("egress_id", "exit1"))
                .put("crypto", new JSONObject()
                        .put("psk", "1a".repeat(32)).put("server_public_key", "2b".repeat(32)))
                .put("camouflage", new JSONObject());
    }

    private static String link(JSONObject profile) {
        return "mbox://" + Base64.getUrlEncoder().withoutPadding()
                .encodeToString(profile.toString().getBytes(StandardCharsets.UTF_8));
    }

    private static JSONObject bundle(JSONObject p) throws Exception {
        JSONObject entry = new JSONObject().put("id", "one").put("link", link(p));
        return new JSONObject().put("version", 2).put("profiles", new JSONArray().put(entry));
    }

    private static JSONObject incoming(JSONObject bundle) throws Exception {
        return SubscriptionStore.validate(null, bundle, true);
    }

    @Test public void sizeLimitIncludesTheSchemeAndFragment() throws Exception {
        String valid = link(profile()) + "#";
        String limit = valid + "a".repeat(64 * 1024 - valid.length());
        assertEquals(limit, ProfileStore.extractProvisioningLink(limit));
        assertThrows(Exception.class, () -> ProfileStore.extractProvisioningLink(limit + "x"));
    }

    @Test public void diagnosticCodesDoNotIncludeUntrustedMessages() throws Exception {
        String secret = "https://example.invalid/sub/DO_NOT_LOG";
        assertEquals("DNS", SubscriptionStore.category(new java.net.UnknownHostException(secret)));
        assertEquals("TIMEOUT", SubscriptionStore.category(new java.net.SocketTimeoutException(secret)));
        assertEquals("TLS", SubscriptionStore.category(new javax.net.ssl.SSLHandshakeException(secret)));
        assertEquals("FAILED", SubscriptionStore.category(new Exception(secret)));
        JSONObject broken = bundle(profile());
        broken.getJSONArray("profiles").getJSONObject(0).put("link", "mbox://!" + secret);
        Exception bad = assertThrows(Exception.class, () -> incoming(broken));
        assertEquals("PROFILE_1_FAILED", SubscriptionStore.category(bad));
    }

    @Test public void optionalMirrorsAndMuxDoNotChangeTheSelectedEndpoint() throws Exception {
        JSONObject p = profile();
        p.getJSONObject("transport").put("mux", new JSONObject().put("streams", 12));
        JSONArray mirrors = new JSONArray().put("https://mirror.invalid/placeholder");
        JSONObject b = bundle(p).put("mirrors", mirrors)
                .put("extensions", new JSONObject().put("mirrors", mirrors))
                .put("account", new JSONObject().put("traffic_limit_bytes", 7000000000L)
                        .put("traffic_used_bytes", 4900000000L).put("unknown", mirrors));
        b.getJSONArray("profiles").getJSONObject(0).put("mirrors", mirrors);
        JSONObject accepted = incoming(b);
        assertFalse(accepted.toString().contains("mirror.invalid"));
        assertEquals(4900000000L, accepted.getJSONObject("account").getLong("traffic_used_bytes"));
        JSONArray entries = accepted.getJSONArray("profiles");
        assertEquals(1, entries.length());
        ProfileStore.Candidate c = ProfileStore.parseLink(entries.getJSONObject(0).getString("link"));
        assertEquals("https://example.invalid/site", c.endpoint);
        assertEquals("exit1", c.egressId);
        assertFalse(c.requiresDangerousConsent());
    }

    @Test public void optionalPeriodMetadata() throws Exception {
        JSONObject doc = bundle(profile());
        for (Object value : new Object[]{1800000000, 2500000000L, 0, -1, JSONObject.NULL, "later"}) {
            doc.put("account", new JSONObject().put("period_end", value));
            JSONObject account = incoming(doc).getJSONObject("account");
            assertEquals(value instanceof Number && ((Number)value).longValue()>0,
                    account.has("period_end"));
        }
    }

    @Test public void omittedOptionalFieldsUseLocalDefaults() throws Exception {
        JSONObject p = profile();
        JSONObject accepted = incoming(bundle(p));
        assertFalse(accepted.has("account"));
        ProfileStore.Candidate c = ProfileStore.parseLink(link(p));
        assertEquals("user1", c.name);
        assertEquals("cronet", c.androidHttpStack);
        assertEquals("", c.quicUrl);
        assertFalse(c.requiresDangerousConsent());
        p.put("name", JSONObject.NULL);
        p.getJSONObject("transport").put("android_http_stack", JSONObject.NULL);
        assertEquals("Friendly name", ProfileStore.parseLink(link(p) + "#Friendly%20name").name);
    }

    @Test public void noFallbackForRouteOrSecrets() throws Exception {
        JSONObject p = profile();
        p.getJSONObject("transport").remove("egress_id");
        assertThrows(Exception.class, () -> incoming(bundle(p)));
        // Previously stored links are still readable, without inventing a route.
        assertEquals("", ProfileStore.parseLink(link(p)).egressId);
        SubscriptionStore.validate(null, bundle(p), false);
        p.getJSONObject("transport").put("egress_id", JSONObject.NULL);
        assertThrows(Exception.class, () -> incoming(bundle(p)));
        for (String key : new String[]{"psk", "server_public_key"}) {
            JSONObject other = profile();
            other.getJSONObject("crypto").remove(key);
            assertThrows(Exception.class, () -> incoming(bundle(other)));
        }
        assertThrows(Exception.class, () -> incoming(bundle(profile().put("client_id", JSONObject.NULL))));
        assertThrows(Exception.class, () -> incoming(bundle(profile().put("v", 2))));
    }

    @Test public void diagnosticsMixedIdentitiesAndDuplicateIdsRemainInvalid() throws Exception {
        JSONObject unsafe = profile().put("diagnostics", new JSONObject().put("network_debug", true));
        assertThrows(Exception.class, () -> incoming(bundle(unsafe)));
        JSONObject mixed = bundle(profile());
        mixed.getJSONArray("profiles").put(new JSONObject().put("id", "two")
                .put("link", link(profile().put("client_id", "user2"))));
        assertThrows(Exception.class, () -> incoming(mixed));
        JSONObject duplicate = bundle(profile());
        duplicate.getJSONArray("profiles").put(duplicate.getJSONArray("profiles").getJSONObject(0));
        assertThrows(Exception.class, () -> incoming(duplicate));
    }

    @Test public void v2CacheCanBeReadAgainAfterProjection() throws Exception {
        JSONObject p = profile().put("diagnostics", new JSONObject()
                .put("future_flag", true).put("network_debug", JSONObject.NULL));
        JSONObject response = bundle(p).put("name", JSONObject.NULL)
                .put("extensions", new JSONObject().put("next", 7))
                .put("account", new JSONObject().put("period_end", 1900000000));
        JSONObject clean = incoming(response);
        assertFalse(clean.has("extensions"));
        JSONObject cached = SubscriptionStore.validate(null, new JSONObject(clean.toString()), false);
        assertEquals(1900000000L, cached.getJSONObject("account").getLong("period_end"));
        String saved = cached.getJSONArray("profiles").getJSONObject(0).getString("link");
        assertEquals(link(p), saved);
        assertEquals("exit1", ProfileStore.parseLink(saved).egressId);
        assertFalse(ProfileStore.parseLink(saved).requiresDangerousConsent());
        p.getJSONObject("diagnostics").put("network_debug", "false");
        assertThrows(Exception.class, () -> incoming(bundle(p)));
        p.getJSONObject("diagnostics").put("network_debug", true);
        assertThrows(Exception.class, () -> incoming(bundle(p)));
    }
}
