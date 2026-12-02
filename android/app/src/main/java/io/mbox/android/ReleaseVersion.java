package io.mbox.android;

import java.net.URL;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** MBox's numeric release scheme, including beta.N.M. No lexical ordering. */
final class ReleaseVersion {
    private static final Pattern VERSION = Pattern.compile(
            "^v?(\\d+)\\.(\\d+)\\.(\\d+)(?:-(alpha|beta|rc)\\.(\\d+)(?:\\.(\\d+))?)?$",
            Pattern.CASE_INSENSITIVE);

    static boolean valid(String value) { return parts(value) != null; }
    static boolean stable(String value) {
        int[] p = parts(value);
        return p != null && p[3] == 4;
    }
    // Display only: laboratory suffixes must not become valid update tags.
    static String displayType(String value) {
        if (value != null) {
            for (String suffix : new String[]{"-udp-lab", "-lab"}) {
                if (value.endsWith(suffix) && valid(value.substring(0, value.length() - suffix.length())))
                    return "Lab";
            }
        }
        int[] p = parts(value);
        if (p == null) return "Unknown";
        return switch (p[3]) {
            case 1 -> "Alpha";
            case 2 -> "Beta";
            case 3 -> "RC";
            default -> "Stable";
        };
    }
    static String name(String value) { return value.startsWith("v") ? value.substring(1) : value; }
    static boolean newer(String candidate, String current) {
        int[] a = parts(candidate), b = parts(current);
        if (a == null || b == null) return false;
        for (int i = 0; i < a.length; i++) {
            if (a[i] != b[i]) return a[i] > b[i];
        }
        return false;
    }
    static String choose(String current, boolean beta, String stable, String latest) {
        // The beta channel includes stable releases as well. Never offer an older
        // published version simply because it has a newer publication timestamp.
        String selected = latest;
        if ((!beta && stable != null) || newer(stable, latest) || !valid(latest)) selected = stable;
        return newer(selected, current) ? selected : null;
    }
    private static int[] parts(String version) {
        if (version == null) return null;
        Matcher m = VERSION.matcher(version);
        if (!m.matches()) return null;
        try {
            String phase = m.group(4);
            int rank = phase == null ? 4 : "rc".equalsIgnoreCase(phase) ? 3
                    : "beta".equalsIgnoreCase(phase) ? 2 : 1;
            return new int[] { Integer.parseInt(m.group(1)), Integer.parseInt(m.group(2)),
                    Integer.parseInt(m.group(3)), rank,
                    m.group(5) == null ? 0 : Integer.parseInt(m.group(5)),
                    m.group(6) == null ? 0 : Integer.parseInt(m.group(6)) };
        } catch (NumberFormatException invalid) { return null; }
    }
    static boolean allowedDownload(URL url) {
        String host = url.getHost().toLowerCase(Locale.ROOT);
        return "https".equalsIgnoreCase(url.getProtocol()) && url.getUserInfo() == null
                && (url.getPort() == -1 || url.getPort() == 443)
                && (host.equals("github.com") || host.equals("release-assets.githubusercontent.com")
                    || host.equals("objects.githubusercontent.com") || host.equals("github-releases.githubusercontent.com"));
    }
    private ReleaseVersion() {}
}
