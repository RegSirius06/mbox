package io.mbox.android;

/** Display the owner's name verbatim; do not infer geography from routing IDs. */
final class ProfileFlag {
    static String label(String name) {
        if (name == null || name.isEmpty()) return "\u25cb";
        // Common emoji/pictograph ranges, regional flags, keycaps and explicit
        // emoji presentation. This is decoration, not a Unicode validator.
        boolean decorated = name.codePoints().anyMatch(cp ->
                (cp >= 0x1F000 && cp <= 0x1FAFF) || (cp >= 0x2600 && cp <= 0x27BF)
                || cp == 0xFE0F || cp == 0x20E3);
        return decorated ? name : "\u25cb " + name;
    }
    private ProfileFlag() {}
}
