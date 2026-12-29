package io.mbox.android;

import java.util.function.Consumer;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Per-core, fixed-label diagnostics. Never persist raw core output or session IDs. */
final class Mbd3EventDiagnostics {
    private static final String PREFIX = "^(?:\\d{4}/\\d{2}/\\d{2} \\d{2}:\\d{2}:\\d{2} )?NET stage=MBD3 code=";
    private static final Pattern MARKER = Pattern.compile(PREFIX + "(APTCP_BOUND|PREFLIGHT_DEADLINE|PREFLIGHT_ALL_404|"
            + "PREFLIGHT_(?:BUILD|EXCHANGE|HTTP_[1-5][0-9]{2}|REPLY)_(?:QUIC|HTTPS)|(?:OPEN|RESUME|PREFLIGHT)_(?:OK|FAILED)_(?:QUIC|HTTPS)|PASSIVE_WAIT|PASSIVE_RESUME|PLANNED_SWITCH|CARRIER_LOST|CARRIER_RESUMED|MANUAL_RECONNECT|AUTO_RECONNECT|RECOVERY_WAKE_RETRY|STANDBY_(?:READY|USED|DROPPED|OPEN_FAILED|DOWN_FAILED)_(?:QUIC|HTTPS)|RECOVERY_WINDOW index=[1-5]|RECOVERY_PAUSE seconds=(?:10|30|60|120))$");
    private static final Pattern QUIC_START = Pattern.compile("^(?:\\d{4}/\\d{2}/\\d{2} \\d{2}:\\d{2}:\\d{2} )?"
            + "QUIC_DIAG stage=START code=(SECOND_SOCKET|PRIMARY_OK|SMALL_OK|FAILED)$");
    static String quicStart(String line) {
        if (line == null || line.length() > 128) return null;
        Matcher m = QUIC_START.matcher(line);
        return m.matches() ? "QUIC_HANDSHAKE_" + m.group(1) : null;
    }
    // Exact diagnostic emitted by client/streams.go for a denied logical OPEN.
    private static final Pattern ACCOUNT = Pattern.compile("^(?:\\d{4}/\\d{2}/\\d{2} \\d{2}:\\d{2}:\\d{2} )?STREAM [1-9][0-9]{0,9} server error: account limit\\z");
    private boolean accountReported;
    private final Consumer<String> event;
    private long lostAt = -1, generation;
    private String path;
    private boolean bound, awaitingPath;

    Mbd3EventDiagnostics(Consumer<String> event) { this.event = event; }

    void accept(String line, long now) {
        if (line == null || line.length() > 128) return;
        if (!accountReported && ACCOUNT.matcher(line).matches()) {
            accountReported = true;
            event.accept("MBD3_ACCOUNT_LIMIT");
            return;
        }
        Matcher m = MARKER.matcher(line);
        if (!m.matches()) return;
        String marker = m.group(1);
        if (marker.equals("APTCP_BOUND")) {
            if (!bound) { bound = true; event.accept("MBD3_APTCP_BOUND"); }
        } else if (marker.equals("CARRIER_LOST")) {
            if (lostAt < 0) {
                lostAt = now;
                awaitingPath = true;
                event.accept("MBD3_CARRIER_LOST");
            }
        } else if (marker.equals("CARRIER_RESUMED")) {
            if (lostAt >= 0) {
                event.accept("MBD3_CARRIER_RESUMED");
                event.accept("MBD3_RECOVERY_MS_" + Math.max(0, now - lostAt));
                lostAt = -1;
            }
        } else if (marker.endsWith("_RECONNECT") || marker.equals("RECOVERY_WAKE_RETRY") || marker.startsWith("STANDBY_")
                || marker.startsWith("OPEN_") || marker.startsWith("RESUME_") || marker.startsWith("PREFLIGHT_")
                || marker.startsWith("PASSIVE_") || marker.equals("PLANNED_SWITCH")) {
            event.accept("MBD3_" + marker);
        } else if (marker.startsWith("RECOVERY_WINDOW")) {
            event.accept("MBD3_RECOVERY_WINDOW_" + marker.substring(marker.lastIndexOf('=') + 1));
        } else {
            event.accept("MBD3_RECOVERY_PAUSE_SECONDS_" + marker.substring(marker.lastIndexOf('=') + 1));
        }
    }

    // Called only after both authenticated Go health and current Android gateway validation.
    void verified(String next, long gen) {
        if (gen <= 0 || !("QUIC".equals(next) || "HTTPS".equals(next))) return;
        if (awaitingPath || !next.equals(path) || generation != gen) {
            event.accept("MBD3_PATH_VERIFIED_" + next + "_GEN_" + gen);
            if (path != null && !next.equals(path)) event.accept("MBD3_SWITCH_" + path + "_TO_" + next);
            path = next;
            generation = gen;
            awaitingPath = false;
        }
    }

    void exhausted(long now) {
        if (lostAt >= 0) {
            event.accept("MBD3_RECOVERY_EXHAUSTED_MS_" + Math.max(0, now - lostAt));
            lostAt = -1;
        }
    }

    void ended(long now) {
        if (lostAt >= 0) {
            event.accept("MBD3_RECOVERY_INTERRUPTED_MS_" + Math.max(0, now - lostAt));
            lostAt = -1;
        }
    }
}
