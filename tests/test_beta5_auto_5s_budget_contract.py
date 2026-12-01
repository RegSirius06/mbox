"""AUTO recovery guardrails. Full parallel authenticated race still pending."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'
S = (JAVA / 'MBoxVpnService.java').read_text()
P = (JAVA / 'TransportPolicy.java').read_text()
Q = (JAVA / 'QuicFailback.java').read_text()
T = (JAVA / 'TransportSettings.java').read_text()

def test_one_shared_activation_deadline_with_legacy_five_second_budget():
    part=S.split('private synchronized Process startCoreTransport(', 1)[1].split('private List<String> resolveEndpointAddresses',1)[0]
    # MBD2 keeps its original five-second total. The opt-in MBD3 has a
    # separate experimental startup budget for APTCP binding, not a second deadline.
    assert 'long attemptDeadline = SystemClock.elapsedRealtime() + (TransportSettings.mbd3(this) ? 30_000L : 5_000L);' in part
    assert part.count('long attemptDeadline =') == 1
    assert 'waitForCore(process, coreReady, attemptDeadline)' in part
    assert 'waitForRemoteVerification(process, remoteVerified, attemptDeadline)' in part
    assert 'waitForRemoteVerification(process, remoteVerified);' not in part
    assert 'Math.min(200, Math.max(1, deadline - SystemClock.elapsedRealtime()))' in S
    assert 'new QuicLabTransport(this, underlyingNetwork, attemptDeadline)' in S
    gateway = (JAVA / 'QuicLabTransport.java').read_text()
    assert 'elapsedRealtime() < deadline' in gateway

def test_fifteen_failed_cycles_degrade_but_keep_retrying():
    part=S.split('if (immediateHttpsFallback) {',1)[1].split('long actualDelay',1)[0]
    assert 'int failedCycles = recoveryBudget.recordFailedCycle();' in part
    assert 'if (labDeadlineExceeded()) {' not in part
    degraded = part.split('if (recoveryBudget.exhausted()) {', 1)[1]
    assert 'reconnectDelay = RECONNECT_MAX_MS;' in degraded
    assert 'if (!wasDegraded) notifyDegradedRecovery();' in degraded
    assert 'continue;' not in degraded and 'break;' not in degraded and 'return;' not in degraded
    assert 'terminalFailure = true;' not in part
    assert 'PREF_TERMINAL_FAILURE' not in part
    assert 'RECOVERY_TERMINAL_5' not in S
    assert 'RECOVERY_DEGRADED' in S
    assert 'if (isScreenAsleep()) {' in part
    assert S.count('recoveryBudget.manualRetry();') >= 1
    assert 'jitteredReconnectDelay(reconnectDelay)' in S
    assert 'awaitRetryDelay(actualDelay, attemptNetworkGeneration, attemptSleepSignal)' in S


def test_restored_retry_budget_is_not_a_terminal_lock():
    restore = S.split('recoveryBudget.restore(', 1)[1].split('connectivityManager =', 1)[0]
    assert 'PREF_TERMINAL_FAILURE' in restore
    assert 'recoveryBudget.exhausted()' not in restore
    switch = S.split('private void requestSwitch(', 1)[1].split('private static long jitteredReconnectDelay', 1)[0]
    assert 'terminalFailure = true;' in switch
    assert '.putBoolean(PREF_TERMINAL_FAILURE, true)' in switch
    assert 'while (terminalFailure && desiredRunning) recoveryGate.wait();' in S

def test_failback_is_bounded_and_not_continuous():
    assert 'FAILBACK_MAX_MS = 300_000L' in P
    assert 'ThreadLocalRandom.current().nextLong(low, high + 1)' in P
    assert 'Automatic QUIC failback (adaptive interval)' in T
    assert 'PROBE_TIMEOUT_MS = 5_000' in Q
    assert 'exponential-backoff' not in T
    assert 'https-first' not in T
    assert 'startProbe(context, network)' in Q
    assert Q.index('deadline = SystemClock.elapsedRealtime() + PROBE_TIMEOUT_MS') < Q.index('startProbe(context, network)')
