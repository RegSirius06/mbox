package io.mbox.android;

import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** A snapshot of one native process, never a network probe or a traffic log. */
final class CoreDiagnostics {
    private static final String PREFIX = "^(?:\\d{4}/\\d{2}/\\d{2} \\d{2}:\\d{2}:\\d{2} )?";
    private static final Pattern BUILD = Pattern.compile(PREFIX + "NET stage=PROCESS code=CORE_BUILD ([A-Za-z0-9._-]{1,64})$");
    private static final Pattern STATS = Pattern.compile(PREFIX + "NET stage=STATS code=CORE_STATS"
            + " tcp_up=(\\d{1,20}) tcp_down=(\\d{1,20}) udp_up=(\\d{1,20}) udp_down=(\\d{1,20})"
            + " udp_up_bytes=(\\d{1,20}) udp_down_bytes=(\\d{1,20}) tcp_flows=(\\d{1,6}) udp_flows=(\\d{1,6})$");
    private static final Pattern PID = Pattern.compile(PREFIX + "NET stage=PROCESS code=CORE_PID pid=([0-9]{1,10})$");
    private static final Pattern HEALTH = Pattern.compile(PREFIX + "NET stage=MBOX_HEALTH code=OK$");
    private static final Pattern HTTP = Pattern.compile(PREFIX + "NET stage=HTTP code=FAIL_(OPEN|UP|DOWN)_([1-5][0-9]{2}|TIMEOUT|IO)$");

    private static final Pattern RESOURCE = Pattern.compile(PREFIX + "NET stage=RESOURCE code=(CORE|QUIC)"
            + " rss_kib=(-1|[0-9]{1,19}) peak_rss_kib=(-1|[0-9]{1,19}) cpu_ms=(-1|[0-9]{1,19})$");

    static String resourceEvent(String line, String expectedRole) {
        if (line == null || line.length() > 160) return null;
        Matcher m = RESOURCE.matcher(line);
        if (!m.matches() || !m.group(1).equals(expectedRole)) return null;
        try {
            long rss = Long.parseLong(m.group(2)), peak = Long.parseLong(m.group(3)), cpu = Long.parseLong(m.group(4));
            return "RES_" + m.group(1) + "_RSS_KIB_" + resourceNumber(rss)
                    + "_PEAK_KIB_" + resourceNumber(peak) + "_CPU_MS_" + resourceNumber(cpu);
        } catch (NumberFormatException invalid) { return null; }
    }

    private static String resourceNumber(long v) { return v < 0 ? "NA" : Long.toString(v); }

    static int parseCorePid(String line) {
        if (line == null || line.length() > 128) return 0;
        Matcher m = PID.matcher(line);
        if (!m.matches()) return 0;
        try { return Integer.parseInt(m.group(1)); }
        catch (NumberFormatException invalid) { return 0; }
    }

    static boolean healthVerified(String line) {
        return line != null && line.length() <= 128 && HEALTH.matcher(line).matches();
    }

    static String httpFailure(String line) {
        if (line == null || line.length() > 128) return null;
        Matcher m = HTTP.matcher(line);
        return m.matches() ? "CORE_HTTP_" + m.group(1) + "_" + m.group(2) : null;
    }

    private volatile String build = "unknown", stats = "No core sample yet";
    private volatile long sampledAt;
    static volatile String lastFatal = "none";

    /** Returns a safe export label only for a valid build marker. */
    String acceptBuild(String line) {
        if (line == null || line.length() > 128) return null;
        Matcher m = BUILD.matcher(line);
        if (!m.matches()) return null;
        build = m.group(1);
        return "CORE_BUILD_" + build.replace('.', '_').replace('-', '_').toUpperCase(Locale.ROOT);
    }

    boolean acceptStats(String line, long now) {
        if (line == null || line.length() > 320) return false;
        Matcher m = STATS.matcher(line);
        if (!m.matches()) return false;
        // Validate unsigned 64-bit counters; do not retain arbitrary log text.
        try { for (int i = 1; i <= 8; i++) Long.parseUnsignedLong(m.group(i)); }
        catch (NumberFormatException invalid) { return false; }
        stats = "TCP queued UP / DOWN bytes: " + m.group(1) + " / " + m.group(2)
                + "\nUDP local input / queued DOWN packets: " + m.group(3) + " / " + m.group(4)
                + "\nUDP local input / queued DOWN bytes: " + m.group(5) + " / " + m.group(6)
                + "\nTCP streams / UDP flows: " + m.group(7) + " / " + m.group(8);
        sampledAt = now;
        return true;
    }

    String describe(long now) {
        return "Core build: " + build + "\n" + stats
                + (sampledAt == 0 ? "" : "\nCore sample age: " + Math.max(0, now - sampledAt) / 1000 + " s")
                + "\nLast core fatal event: " + lastFatal;
    }

    static String formatDelay(long millis) {
        if (millis < 1_000) {
            return millis + " ms";
        }
        if (millis % 1_000 == 0) {
            return (millis / 1_000) + " s";
        }
        return String.format(java.util.Locale.ROOT, "%.1f s", millis / 1000.0);
    }

    static String safeMessage(Throwable error) {
        String value = error.getMessage();
        if (value == null || value.isEmpty()) {
            value = error.getClass().getSimpleName();
        }
        return value.length() > 180 ? value.substring(0, 180) : value;
    }

}
