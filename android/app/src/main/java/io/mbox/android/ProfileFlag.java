package io.mbox.android;

import java.util.Arrays;
import java.util.Locale;

/** Country-style exit IDs are a display convention, not a geolocation lookup. */
final class ProfileFlag {
    static String forExit(String exitId) {
        if (exitId == null || !exitId.matches("[A-Za-z]{2}")) return "\u25cb";
        String code = exitId.toUpperCase(Locale.ROOT);
        if (!Arrays.asList(Locale.getISOCountries()).contains(code)) return "\u25cb";
        return new String(Character.toChars(0x1F1E6 + code.charAt(0) - 'A'))
                + new String(Character.toChars(0x1F1E6 + code.charAt(1) - 'A'));
    }
    private ProfileFlag() {}
}
