package io.mbox.android;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Local, bounded diagnostic vocabulary shared with the Go core. */
final class CoreExitReason {
    private static final Pattern MARKER = Pattern.compile(
            "^(?:\\d{4}/\\d{2}/\\d{2} \\d{2}:\\d{2}:\\d{2} )?NET stage=PROCESS code=CORE_FATAL_"
            + "(CONFIG|OPEN|LISTEN|ACCEPT|HEALTH|UP_SESSION_LOST|DOWN_SESSION_LOST|UP_UNAVAILABLE|"
            + "DOWN_UNAVAILABLE|DOWN_PROTOCOL|DOWN_AUTH|DOWN_ORDER|DOWN_MEMORY|DOWN_FRAME|INTERNAL)$");

    static String eventLabel(String line) {
        if (line == null || line.length() > 128) return null;
        Matcher match = MARKER.matcher(line);
        return match.matches() ? "CORE_FATAL_" + match.group(1) : null;
    }

    private CoreExitReason() {}
}
