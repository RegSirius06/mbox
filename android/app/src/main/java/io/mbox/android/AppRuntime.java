package io.mbox.android;

/**
 * Local plumbing shared by the Android wrapper, the generated MBox client
 * config and HEV. These values never identify a remote server or a user.
 */
final class AppRuntime {
    static final String SOCKS_HOST = "127.0.0.1";
    static final int SOCKS_PORT = 10890;
    static final int MTU = 1500;

    // RFC 2544 benchmarking space is intentionally used for the private TUN.
    static final String TUN_IPV4 = "198.18.0.1";
    static final String TUN_IPV6 = "fdfe:dcba:9876::1";
    static final String MAP_DNS = "198.18.0.2";
    static final String MAP_NETWORK = "100.64.0.0";
    static final String MAP_NETMASK = "255.192.0.0";

    // Only debug builds may read legacy laboratory gateway assets.
    // Release UDP forwarding uses authenticated MBox frames and is separate.
    static boolean udpLabEnabled(android.content.Context context) {
        return (context.getApplicationInfo().flags &
                android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0;
    }

    // Keep the persisted profile schema readable by old clients. Android core
    // never binds this legacy TCP address; MBOX_HEV_UNIX is mandatory there.
    static String socksListen() {
        return SOCKS_HOST + ":" + SOCKS_PORT;
    }

    static String socksSocket(android.content.Context context) throws Exception {
        java.io.File dir = context.getDir("ipc", android.content.Context.MODE_PRIVATE);
        android.system.Os.chmod(dir.getAbsolutePath(), 0700);
        String path = new java.io.File(dir, "s").getAbsolutePath();
        if (path.getBytes(java.nio.charset.StandardCharsets.UTF_8).length >= 108)
            throw new java.io.IOException("Private SOCKS socket path too long");
        return path;
    }

    static String hevConfig(String socket) {
        return "tunnel:\n" +
                "  mtu: " + MTU + "\n" +
                "  ipv4: " + TUN_IPV4 + "\n" +
                "  ipv6: '" + TUN_IPV6 + "'\n" +
                "  icmp: 'off'\n" +
                "\n" +
                "socks5:\n" +
                "  address: '" + socket.replace("'", "''") + "'\n" +
                "  port: 0\n" +
                // Fail closed: HEV must never open a physical UDP relay socket.
                // TCP relay mode keeps UDP in the local HEV/SOCKS connection;
                // production MBox UDP forwarding is authenticated and encrypted.
                // Unsupported destinations fail closed, without direct fallback.
                "  udp: 'tcp'\n" +
                "\n" +
                "mapdns:\n" +
                "  address: " + MAP_DNS + "\n" +
                "  port: 53\n" +
                "  network: " + MAP_NETWORK + "\n" +
                "  netmask: " + MAP_NETMASK + "\n" +
                "  cache-size: 10000\n" +
                "\n" +
                "misc:\n" +
                "  log-level: warn\n";
    }

    static android.os.ParcelFileDescriptor establish(android.net.VpnService.Builder builder) {
        builder
                .setSession("MBox")
                .setMtu(AppRuntime.MTU)
                .addAddress(AppRuntime.TUN_IPV4, 32)
                .addAddress(AppRuntime.TUN_IPV6, 128)
                .addRoute("0.0.0.0", 0)
                .addRoute("::", 0)
                .addDnsServer(AppRuntime.MAP_DNS);

        // Do NOT exclude the application UID. Only the Cronet engine is
        // explicitly bound to the selected underlying physical Network.
        // An arbitrary socket created elsewhere in this app must stay in
        // the VPN and therefore cannot silently become a bypass path.
        return builder.establish();
    }

    static java.io.File writeHevConfig(android.content.Context c) throws Exception {
        java.io.File config = new java.io.File(c.getFilesDir(), "hev.yml");
        try (java.io.FileOutputStream out = new java.io.FileOutputStream(config, false)) {
            out.write(hevConfig(socksSocket(c)).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            out.getFD().sync();
        }
        return config;
    }

    private AppRuntime() {}
}
