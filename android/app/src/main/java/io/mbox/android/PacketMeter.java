package io.mbox.android;

import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;

/** One instance per TUN. Only the live socket lookup cache sees tuples. */
final class PacketMeter {
    interface Resolver {
        String owner(int protocol, InetSocketAddress local, InetSocketAddress remote);
    }
    interface Sink {
        void add(String app, boolean down, int bytes);
    }
    static final String UNKNOWN = "", INTERNAL = "-";
    private final Resolver resolver;
    private final LinkedHashMap<Key,Flow> flows = new LinkedHashMap<Key,Flow>(128, .75f, true) {
        @Override protected boolean removeEldestEntry(Map.Entry<Key,Flow> e) { return size() > 4096; }
    };
    private final Key lookup = new Key();

    PacketMeter(Resolver resolver) { this.resolver = resolver; }
    void reset() { flows.clear(); }

    private static int u16(byte[] packet, int i) {
        return ((packet[i] & 255) << 8) | (packet[i+1] & 255);
    }

    private static final class Key {
        final byte[] addresses = new byte[32];
        int len, local, remote, proto;
        Key() {}
        Key(Key other) {
            System.arraycopy(other.addresses, 0, addresses, 0, addresses.length);
            len = other.len; local = other.local; remote = other.remote; proto = other.proto;
        }
        InetSocketAddress socket(int index, int port) throws java.net.UnknownHostException {
            return new InetSocketAddress(InetAddress.getByAddress(Arrays.copyOfRange(addresses, index, index+len)), port);
        }
        @Override public int hashCode() {
            return (Arrays.hashCode(addresses)*31 + local)*31 + remote + 65537*proto;
        }
        @Override public boolean equals(Object obj) {
            if (!(obj instanceof Key)) return false;
            Key k = (Key)obj;
            return k.len == len && k.local == local && k.remote == remote && k.proto == proto
                    && Arrays.equals(addresses, k.addresses);
        }
    }

    // TCP sequence numbers are modulo 2^32. Keep a bounded set of disjoint
    // ranges for reordered packets; never count a retransmitted prefix twice.
    static final class Sequence {
        private final long[] lo = new long[16], hi = new long[16];
        private int n;
        private long next;
        int unique(int seq, int length) {
            if (length <= 0) return 0;
            long start = next + (int)(seq - next), end = start + length;
            if (n == 0) next = end;
            next = Math.max(next, end);
            int i = 0, added = length;
            while (i < n && hi[i] < start) i++;
            int j = i;
            while (j < n && lo[j] <= end) {
                added -= (int)Math.max(0, Math.min(end, hi[j]) - Math.max(start, lo[j]));
                start = Math.min(start, lo[j]); end = Math.max(end, hi[j]);
                j++;
            }
            if (i == j && n == lo.length) {
                // Approximate a very old hole as filled under extreme reordering.
                if (i <= 1) { lo[0] = Math.min(lo[0], start); hi[0] = Math.max(hi[0], end); return added; }
                hi[0] = hi[1];
                System.arraycopy(lo,2,lo,1,n-2); System.arraycopy(hi,2,hi,1,n-2);
                n--; i--; j--;
            }
            System.arraycopy(lo,j,lo,i+1,n-j); System.arraycopy(hi,j,hi,i+1,n-j);
            lo[i] = start; hi[i] = end; n += 1-(j-i);
            return added;
        }
    }
    private static final class Flow {
        final Sequence up = new Sequence(), down = new Sequence();
        long seen;
        String owner = UNKNOWN;
        int syn;
    }

    void accept(byte[] p, int size, boolean down, long now, Sink sink) {
        if (size < 20 || size > p.length) return;
        int v = (p[0] & 255) >>> 4, offset, addr, proto, len;
        if (v == 4) {
            if ((u16(p, 6) & 0x3fff) != 0 || u16(p, 2) != size) return;
            offset = 4*(p[0] & 15); addr = 12; len = 4; proto = p[9] & 255;
            if (offset < 20) return;
        } else if (v == 6 && size >= 40 && u16(p, 4)+40 == size) {
            offset = 40; addr = 8; len = 16; proto = p[6] & 255;
            for (int i=0; i<8 && (proto==0 || proto==43 || proto==60); i++) {
                if (offset+2 > size) return;
                int next = p[offset] & 255;
                offset += 8*((p[offset+1] & 255)+1); proto = next;
            }
        } else return;
        if ((proto != 6 && proto != 17) || offset+(proto == 6 ? 20 : 8) > size) return;
        int h = proto == 6 ? ((p[offset+12] & 255) >>> 4)*4 : 8;
        if (h < (proto == 6 ? 20 : 8) || offset+h > size) return;
        if (proto == 17 && u16(p, offset+4) != size-offset) return;
        int payload = size-offset-h;
        int flags = proto == 6 ? (p[offset+13] & 255) : 0;
        if (payload == 0 && (flags & 7) == 0) return;
        lookup.proto = proto; lookup.len = len;
        lookup.local = u16(p, offset+(down ? 2 : 0));
        lookup.remote = u16(p, offset+(down ? 0 : 2));
        int remote = addr+(down ? 0 : len);
        // Local HEV virtual DNS exchanges do not traverse the tunnel.
        if (v == 4 && lookup.remote == 53 && u16(p,remote)==0xc612 && u16(p,remote+2)==2) return;
        System.arraycopy(p,addr+(down ? len : 0),lookup.addresses,0,len);
        System.arraycopy(p,remote,lookup.addresses,len,len);
        if (len == 4) Arrays.fill(lookup.addresses, 8, 32, (byte)0);
        int seq = proto == 6 ? (u16(p,offset+4)<<16) | u16(p,offset+6) : 0;
        boolean opening = !down && (flags & 18) == 2;
        Flow flow = flows.get(lookup);
        if (flow == null || now-flow.seen > (proto == 6 ? 300_000 : 5_000) || (opening && flow.syn != seq)) {
            flow = new Flow();
            flow.syn = seq;
            try {
                String name = resolver.owner(proto, lookup.socket(0,lookup.local), lookup.socket(len,lookup.remote));
                if (name != null) flow.owner = name;
            } catch (Exception unknown) { /* API unavailable, no attribution by guessing. */ }
            flows.put(new Key(lookup), flow);
        }
        flow.seen = now;
        if (proto == 6) payload = (down ? flow.down : flow.up).unique(seq + ((flags & 2) >> 1), payload);
        if (payload > 0 && !INTERNAL.equals(flow.owner)) sink.add(flow.owner, down, payload);
        if ((flags & 4) != 0) flows.remove(lookup);
    }
}
