package io.mbox.android;

import java.time.Instant;
import java.util.regex.Pattern;

final class JournalRecord {
    private static final Pattern VALID = Pattern.compile("[A-Z0-9_:-]{1,96}");
    static String format(String label, Instant utc, long elapsed, long sequence, long lost) {
        if (label == null || !VALID.matcher(label).matches()) return null;
        String source = label.startsWith("USER_") ? "USER"
                : label.startsWith("ANDROID_") || label.startsWith("NETWORK_")
                || label.startsWith("SCREEN_") || label.startsWith("UNDERLYING_") ? "ANDROID"
                : label.startsWith("MBD3_") || label.startsWith("CORE_") || label.startsWith("DATAGRAM_")
                || label.startsWith("SESSION_") ? "CORE" : "APP";
        return utc + " mono_ms=" + elapsed + " seq=" + sequence + " source=" + source + " event=" + label
                + (lost > 0 ? " dropped=" + lost : "") + "\n";
    }
    private JournalRecord() {}
}
