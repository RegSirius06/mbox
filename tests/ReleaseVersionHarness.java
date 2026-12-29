package io.mbox.android;

import java.net.URL;
import java.util.Objects;

public final class ReleaseVersionHarness {
    private static void eq(String wanted, String actual) {
        if (!Objects.equals(wanted, actual)) throw new AssertionError("wanted=" + wanted + " got=" + actual);
    }
    private static void check(boolean value) { if (!value) throw new AssertionError(); }
    public static void main(String[] args) throws Exception {
        eq("v1.0.1", ReleaseVersion.choose("1.0.0", false, "v1.0.1", "v1.1.0-rc.1"));
        eq(null, ReleaseVersion.choose("1.0.1", false, "v1.0.0", "v1.0.1"));
        String current = "1.0.0-beta.5.2";
        eq("Beta", ReleaseVersion.displayType(current));
        eq("RC", ReleaseVersion.displayType("1.0.0-rc.1"));
        eq("stable", ReleaseVersion.displayType("1.0.0"));
        eq("v1.0.0", ReleaseVersion.choose("1.0.0-rc.3", false, "v1.0.0", "v1.0.0-rc.3"));
        eq("v1.0.0-rc.1", ReleaseVersion.choose(current, false, null, "v1.0.0-rc.1"));
        eq("v1.0.0", ReleaseVersion.choose("1.0.0-rc.1", false, "v1.0.0", "v1.0.0-rc.2"));
        eq(null, ReleaseVersion.choose("1.0.0-rc.1", true, null, "v1.0.0-beta.5.2"));
        eq("Alpha", ReleaseVersion.displayType("1.0.0-alpha.1"));
        eq("Lab", ReleaseVersion.displayType(current + "-lab"));
        eq("Lab", ReleaseVersion.displayType(current + "-udp-lab"));
        eq("Unknown", ReleaseVersion.displayType("malformed-lab"));
        eq("Unknown", ReleaseVersion.displayType(null));
        check(!ReleaseVersion.valid(current + "-lab"));
        check(!ReleaseVersion.valid(current + "-udp-lab"));
        eq("v1.0.0-beta.6", ReleaseVersion.choose(current, false, null, "v1.0.0-beta.6"));
        eq("v1.0.0", ReleaseVersion.choose(current, false, "v1.0.0", "v1.1.0-beta.1"));
        eq("v1.1.0-beta.1", ReleaseVersion.choose(current, true, "v1.0.0", "v1.1.0-beta.1"));
        eq("v1.0.0", ReleaseVersion.choose(current, true, "v1.0.0", "v1.0.0-beta.6"));
        eq("v1.0.0", ReleaseVersion.choose(current, true, "v1.0.0", null));
        eq("v1.0.0", ReleaseVersion.choose(current, false, "v1.0.0", "v2.0.0-beta.1"));
        eq(null, ReleaseVersion.choose("1.1.0-beta.2", true, "v1.0.0", "v1.1.0-beta.1"));
        eq("v1.1.0", ReleaseVersion.choose("1.1.0-beta.2", true, "v1.1.0", "v1.1.0-beta.3"));
        eq(null, ReleaseVersion.choose("1.1.0-beta.2", false, "v1.0.0", "v1.1.0-beta.3"));
        eq("v1.1.0-beta.3", ReleaseVersion.choose("1.1.0-beta.2", true, "v1.0.0", "v1.1.0-beta.3"));
        eq(null, ReleaseVersion.choose(current, false, null, "v1.0.0-beta.5"));
        eq(null, ReleaseVersion.choose(current, false, null, "v1.0.0-beta.5.1"));
        eq(null, ReleaseVersion.choose(current, false, null, "v1.0.0-beta.5.2"));
        eq("v1.0.0-beta.5.2", ReleaseVersion.choose("1.0.0-beta.5.1", false, null, "v1.0.0-beta.5.2"));
        eq(null, ReleaseVersion.choose(current, true, null, "malformed"));
        eq(null, ReleaseVersion.choose("1.0.0", true, "v1.0.0", "v1.0.0-rc.3"));
        check(ReleaseVersion.newer("v1.0.0-beta.5.10", "1.0.0-beta.5.2"));
        check(ReleaseVersion.newer("v1.0.0-rc.1", "1.0.0-beta.999"));
        check(!ReleaseVersion.newer("v1.0.0-beta.5", "1.0.0-beta.5.1"));
        check(!ReleaseVersion.valid("v1.0.0-beta.5/evil"));
        check(!ReleaseVersion.valid("v999999999999999999.0.0"));
        check(ReleaseVersion.stable("v1.0.0"));
        check(!ReleaseVersion.stable(current));
        check(ReleaseVersion.allowedDownload(new URL("https://github.com/RegSirius06/mbox/releases/download/v1.0.0/MBox-1.0.0-android-arm64.apk")));
        check(ReleaseVersion.allowedDownload(new URL("https://release-assets.githubusercontent.com/asset?token=redacted")));
        check(!ReleaseVersion.allowedDownload(new URL("http://github.com/asset")));
        check(!ReleaseVersion.allowedDownload(new URL("https://github.com.evil.example/asset")));
        check(!ReleaseVersion.allowedDownload(new URL("https://github.com@evil.example/asset")));
        check(!ReleaseVersion.allowedDownload(new URL("https://evil.example@github.com/asset")));
        check(!ReleaseVersion.allowedDownload(new URL("https://github.com:8443/asset")));
        System.out.println("ReleaseVersion OK");
    }
}
