"""Guard the relay budget: reserve the global slot before costly body reads.

With the slot after body/signature, slow uploads can exhaust Apache and Go
resources even when max_slots is configured to a small value. This check is
intentionally source-local: it protects the invariant without a new abstraction.
"""
from pathlib import Path


def test_relay_admits_before_reading_request_body_and_signing_origin():
    source = (Path(__file__).resolve().parents[1] / "relay" / "main.go").read_text()
    handler = source.split("handler := http.HandlerFunc(", 1)[1]
    acquire = handler.index("slot, ok := acquireSlot(cfg)")
    release = handler.index("defer releaseSlot(slot)")
    read = handler.index("io.ReadAll(io.LimitReader(r.Body, cfg.MaxBodyBytes+1))")
    mac = handler.index("signOriginRequest(originSecret,")
    proxy = handler.index("proxy.ServeHTTP(w, r.WithContext(ctx))")
    assert acquire < release < read < mac < proxy
    assert handler.count("slot, ok := acquireSlot(cfg)") == 1
