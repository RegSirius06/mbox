package io.mbox.android;

/** User transport choice; authenticated selection and failback are owned by Go. */
final class TransportPolicy {
    enum Mode { AUTO, HTTPS, QUIC }
    private TransportPolicy() {}
}
