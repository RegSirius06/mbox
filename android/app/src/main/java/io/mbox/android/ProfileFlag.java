package io.mbox.android;

/** Preserve the configured profile name; selection state is rendered separately. */
final class ProfileFlag {
    static String label(String name) {
        return name == null ? "" : name;
    }
    private ProfileFlag() {}
}
