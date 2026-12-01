package io.mbox.android;

import android.content.Context;
import android.net.Network;
import java.util.function.BooleanSupplier;

/** Protected reachability checks using the existing two carriers. */
final class TransportCandidates {
    static TransportRace start(Context context, Network network, boolean enabled, BooleanSupplier current) {
        return new TransportRace(enabled && network != null,
                () -> {
                    try (QuicLabTransport probe = QuicLabTransport.startProbe(context, network)) {
                        return probe.awaitProbe(TransportRace.BUDGET_MS);
                    }
                },
                () -> CronetBridge.probe(context, network), current,
                event -> MBoxEventLog.event(context, event), TransportRace.BUDGET_MS);
    }
    private TransportCandidates() {}
}
