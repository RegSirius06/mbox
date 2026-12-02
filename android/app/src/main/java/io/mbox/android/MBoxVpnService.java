package io.mbox.android;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.system.OsConstants;
import android.content.pm.ServiceInfo;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.VpnService;
import android.os.ParcelFileDescriptor;
import android.os.PowerManager;
import android.os.SystemClock;
import android.util.Log;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

import hev.htproxy.TProxyService;

/** Owns the Android TUN, HEV tun2socks and the native MBox client process. */
public class MBoxVpnService extends VpnService {
    public static final String ACTION_START = "io.mbox.android.START";
    public static final String ACTION_STOP = "io.mbox.android.STOP";
    public static final String ACTION_SWITCH_DIRECT = "io.mbox.android.SWITCH_DIRECT";
    public static final String ACTION_SWITCH_SUBSCRIPTION = "io.mbox.android.SWITCH_SUBSCRIPTION";
    public static final String EXTRA_PROFILE_ID = "mbox.profile_id";
    public static final String EXTRA_PROFILE_INDEX = "mbox.profile_index";
    public static final String ACTION_OPEN_STATUS = "io.mbox.android.OPEN_STATUS";
    // MBOX_BETA43_NOTIFICATION_DIAGNOSTICS: public, non-sensitive channel metadata.
    public static String getNotificationChannelId() { return CHANNEL_ID; }
    public static int getNotificationId() { return NOTIFICATION_ID; }

    public enum State { DISCONNECTED, CONNECTING, VERIFYING, CONNECTED, RECOVERING, SWITCHING, FAILED, STOPPING, STOPPED }

    private static final String TAG = "MBox";
    private static final String CHANNEL_ID = "mbox-vpn";
    private static final int NOTIFICATION_ID = 1;
    private static final String STATE_PREFS = "mbox-vpn-state";
    private static final String PREF_DESIRED_RUNNING = "desired_running";
    private static final String PREF_TERMINAL_FAILURE = "terminal_failure";
    private static final String PREF_FAILED_CYCLES = "failed_cycles";

    private static final long RECONNECT_MIN_MS = 1_000;
    private static final long RECONNECT_MAX_MS = 30_000;
    private static final long STABLE_CONNECTION_MS = 120_000L;
    // Grace controls recovery warnings only.
    private static final String LAB_RECOVERY_PREFS = "mbox-recovery";
    private static final String LAB_RECOVERY_MINUTES_KEY = "grace-minutes";
    private static final int LAB_DEFAULT_GRACE_MINUTES = 15;
    private static final long LAB_SLEEP_RETRY_MS = 120_000;
    private static final int LAB_RECOVERY_NOTIFICATION_ID = 1045;

    private static volatile State state = State.STOPPED;
    private static volatile String lastError = "";
    private static volatile String activeTransport = "";
    private static volatile String datagramState = "off";
    static String getDatagramState() { return datagramState; }
    private static volatile String connectionPhase = "";
    private static volatile CoreDiagnostics coreDiagnostics = new CoreDiagnostics();
    static String getCoreDiagnostics() { return coreDiagnostics.describe(SystemClock.elapsedRealtime()); }
    // MBOX_BETA43_POLISH: process-local, read-only diagnostics; no per-packet polling.
    private static final java.util.concurrent.atomic.AtomicLong connectionAttempts =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong recoveryAttempts =
            new java.util.concurrent.atomic.AtomicLong();
    private static volatile long lastSuccessfulConnectionElapsed;

    private final AtomicBoolean stoppedLogged = new AtomicBoolean(true);
    private final AtomicBoolean stopping = new AtomicBoolean();
    private final AtomicBoolean switching = new AtomicBoolean();
    private volatile long labFailureSince;
    private volatile boolean labWarningSent;
    private final Object sleepRecoveryGate = new Object();
    private final AtomicLong sleepRecoverySignals = new AtomicLong();
    private final AtomicLong underlyingChangeGeneration = new AtomicLong();
    private final AtomicLong lastWakeProbeElapsed = new AtomicLong();
    private final TransportPolicy transportPolicy = new TransportPolicy();
    private final RecoveryBudget recoveryBudget = new RecoveryBudget();
    private final ProtocolRecovery protocolRecovery = new ProtocolRecovery();
    private volatile long mbd3RecoverySince;
    private static volatile String activeProtocol = "";
    static String getActiveProtocol() { return activeProtocol; }
    private final NotificationCoalescer notifications = new NotificationCoalescer(
            new android.os.Handler(android.os.Looper.getMainLooper())::postDelayed, this::publishNotification);
    private final Object recoveryGate = new Object();

    private volatile boolean desiredRunning;
    private volatile boolean terminalFailure;
    private volatile boolean cleaning;
    private Thread supervisor;
    private ResourceDiagnostics resources;
    private volatile Process mbox;
    private volatile int corePid;
    private volatile Mbd3Carriers mbd3Carriers;
    private ParcelFileDescriptor tun;
    private CronetBridge cronetBridge;
    private volatile QuicLabTransport quicLabTransport;
    private ConnectivityManager connectivityManager;
    private UnderlyingNetworkMonitor networkMonitor;
    private BroadcastReceiver wakeReceiver;

    public static State getState() {
        return state;
    }

    public static String getLastError() {
        return lastError;
    }

    public static String getActiveTransport() {
        return activeTransport;
    }
    public static String getConnectionPhase() {
        return connectionPhase;
    }
    public static long getConnectionAttempts() { return connectionAttempts.get(); }
    public static long getRecoveryAttempts() { return recoveryAttempts.get(); }
    public static long getConnectedForSeconds() {
        long since = lastSuccessfulConnectionElapsed;
        return state == State.CONNECTED && since > 0
                ? Math.max(0, (SystemClock.elapsedRealtime() - since) / 1000) : 0;
    }


    @Override
    public void onCreate() {
        super.onCreate();
        resources = new ResourceDiagnostics(this, () -> desiredRunning
                ? (activeProtocol.isEmpty() ? "NONE" : activeProtocol) + "_STATE_" + state.name()
                    + "_PATH_" + ("QUIC".equals(activeTransport) ? "QUIC" : "HTTPS".equals(activeTransport) ? "HTTPS" : "NONE")
                : null);
        MBoxEventLog.event(this, "APP_SERVICE_CREATED");
        NotificationManager manager = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        manager.createNotificationChannel(new NotificationChannel(
                CHANNEL_ID, "MBox VPN", NotificationManager.IMPORTANCE_LOW));
        desiredRunning = getSharedPreferences(STATE_PREFS, MODE_PRIVATE)
                .getBoolean(PREF_DESIRED_RUNNING, false);
        recoveryBudget.restore(getSharedPreferences(STATE_PREFS, MODE_PRIVATE)
                .getInt(PREF_FAILED_CYCLES, 0));
        // A saturated quick-retry budget is not a terminal failure. Preserve
        // explicit/legacy persisted locks until the user retries: beta.5 did
        // not distinguish a failed profile switch from a five-cycle lock.
        terminalFailure = getSharedPreferences(STATE_PREFS, MODE_PRIVATE)
                .getBoolean(PREF_TERMINAL_FAILURE, false);
        connectivityManager = (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
        // Security invariant: restoration may be initiated by Android with a
        // null intent. Diagnose whether the service was actually recreated,
        // without logging profile URLs, account identifiers or credentials.
        Log.i(TAG, "VPN LIFECYCLE onCreate desired=" + desiredRunning
                + " always_on=" + isAlwaysOn()
                + " lockdown=" + isLockdownEnabled());
        wakeReceiver = new BroadcastReceiver() {
            @Override public void onReceive(Context context, Intent intent) {
                if (!desiredRunning) return;
                if (PowerManager.ACTION_DEVICE_IDLE_MODE_CHANGED.equals(intent.getAction())) {
                    PowerManager power = (PowerManager) getSystemService(POWER_SERVICE);
                    if (power != null && power.isDeviceIdleMode()) return;
                }
                // A stopped or recovering core still needs a wake signal; don't
                // restrict this to CONNECTED (only the SIGUSR1 probe needs it).
                sleepRecoverySignals.incrementAndGet();
                synchronized (sleepRecoveryGate) { sleepRecoveryGate.notifyAll(); }
                // Record only recovery-relevant wakes; no periodic logging or polling.
                if (state == State.RECOVERING || state == State.DISCONNECTED)
                    MBoxEventLog.event(MBoxVpnService.this, "RECOVERY_WAKE_SIGNAL");
                // Screen-on and Doze-exit may fire together: one authenticated
                // probe is enough; never probe a disconnected core.
                if (state != State.CONNECTED && !(state == State.RECOVERING && mbd3Carriers != null)) return;
                Process process = mbox;
                if (process != null && process.isAlive()) {
                    int pid = corePid;
                    if (pid > 0) {
                        long now = SystemClock.elapsedRealtime();
                        long previous = lastWakeProbeElapsed.get();
                        if (previous != 0 && now - previous < 10_000L) return;
                        if (!lastWakeProbeElapsed.compareAndSet(previous, now)) return;
                        try {
                            android.os.Process.sendSignal(pid, OsConstants.SIGUSR1);
                            Log.i(TAG, "WAKE_PROBE requested");
                        }
                        catch (RuntimeException failure) { Log.w(TAG, "Wake probe request failed"); }
                    }
                }
            }
        };
        IntentFilter wakeFilter = new IntentFilter();
        wakeFilter.addAction(Intent.ACTION_SCREEN_ON);
        wakeFilter.addAction(android.os.PowerManager.ACTION_DEVICE_IDLE_MODE_CHANGED);
        registerReceiver(wakeReceiver, wakeFilter);
        networkMonitor = new UnderlyingNetworkMonitor(connectivityManager, (previous, current) -> {
            if (!desiredRunning) {
                return;
            }
            underlyingChangeGeneration.incrementAndGet();
            synchronized (sleepRecoveryGate) { sleepRecoveryGate.notifyAll(); }
            markLabUnavailable();
            MBoxEventLog.event(this, current == null ? "NETWORK_LOST" : "NETWORK_CHANGED");
            if (!terminalFailure) updateState(State.RECOVERING, "");
            updatePhase(current == null ? "Physical network lost; waiting for reconnection…"
                    : "Physical network changed; renewing MBox session…");
            Log.i(TAG, "NET stage=NETWORK code="
                    + (current == null ? "UNDERLYING_LOST" : "UNDERLYING_CHANGED"));
            // Full physical loss deliberately ends the logical APTCP session.
            // Available-network changes are handled by the MBD3 supervisor.
            if (current == null) {
                Mbd3Carriers carriers = mbd3Carriers;
                if (carriers != null) carriers.close();
                restartCoreForNetworkChange();
            } else if (mbd3Carriers == null) restartCoreForNetworkChange();
        });
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent == null ? null : intent.getAction();
        // Only log the action category, never intent data or extras. These
        // logs distinguish an Android restart from a user-triggered start.
        String actionKind = ACTION_START.equals(action) ? "start"
                : ACTION_STOP.equals(action) ? "stop" : "system_or_null";
        Log.i(TAG, "VPN LIFECYCLE onStartCommand kind=" + actionKind
                + " flags=" + flags + " desired=" + desiredRunning);
        if (ACTION_STOP.equals(action)) {
            requestStop();
            return START_NOT_STICKY;
        }
        if (ACTION_SWITCH_DIRECT.equals(action) || ACTION_SWITCH_SUBSCRIPTION.equals(action)) {
            requestSwitch(action, intent);
            return START_STICKY;
        }
        if (ACTION_START.equals(action)) {
            if (stopping.get()) return START_NOT_STICKY;
            labFailureSince = 0;
            labWarningSent = false;
            ((NotificationManager) getSystemService(NOTIFICATION_SERVICE))
                    .cancel(LAB_RECOVERY_NOTIFICATION_ID);
            // Manual Retry and automatic recovery share this supervisor.
            protocolRecovery.reset();
            recoveryBudget.manualRetry();
            terminalFailure = false;
            if (!getSharedPreferences(STATE_PREFS, MODE_PRIVATE).edit()
                    .putBoolean(PREF_TERMINAL_FAILURE, false)
                    .putInt(PREF_FAILED_CYCLES, 0).commit()) {
                Log.w(TAG, "Could not persist manual retry state");
            }
            synchronized (recoveryGate) { recoveryGate.notifyAll(); }
            sleepRecoverySignals.incrementAndGet();
            synchronized (sleepRecoveryGate) { sleepRecoveryGate.notifyAll(); }
            setDesiredRunning(true);
        } else if (!desiredRunning) {
            // Android may recreate an Always-on VPN service with a null intent.
            // Treat the platform Always-on state as an explicit request to keep
            // the fail-closed TUN alive across process/service restarts.
            if (android.os.Build.VERSION.SDK_INT >= 24 && isAlwaysOn()) {
                setDesiredRunning(true);
            } else {
                return START_NOT_STICKY;
            }
        }
        beginSupervisorIfNeeded();
        return START_STICKY;
    }

    private void setDesiredRunning(boolean running) {
        desiredRunning = running;
        if (!getSharedPreferences(STATE_PREFS, MODE_PRIVATE).edit().putBoolean(PREF_DESIRED_RUNNING, running).commit()) {
            Log.e(TAG, "Failed to persist desired VPN state");
        }
    }

    private void beginSupervisorIfNeeded() {
        desiredRunning = true;
        markLabUnavailable();
        MBoxEventLog.event(this, "VPN_START");
        resources.start();
        stoppedLogged.set(false);
        synchronized (this) {
            if (supervisor == null || !supervisor.isAlive()) {
                ensureForeground("Connecting…");
                supervisor = new Thread(this::runSupervisor, "MBox-supervisor");
                supervisor.start();
            }
        }
    }

    private void runSupervisor() {
        long reconnectDelay = RECONNECT_MIN_MS;
        boolean hasConnected = false, raceNext = false;
        TransportRace.Gate raceGate = new TransportRace.Gate();

        try {
            // Fail-closed: install the full-route TUN before any outer connection.
            updateState(State.CONNECTING, "");
            TransportSettings.configure(this, transportPolicy);
            updatePhase("Preparing protected VPN interface and HEV…");
            ensureFailClosedVpnInterface();

            while (desiredRunning) {
                maybeNotifyLabRecoveryDelayed();
                if (terminalFailure) {
                    // Keep the TUN/HEV fail-closed for explicit/legacy locks.
                    // Only a user action can reopen this gate.
                    updateState(State.FAILED, "VPN recovery requires manual retry");
                    updatePhase("Auto recovery stopped; manual retry required");
                    synchronized (recoveryGate) {
                        while (terminalFailure && desiredRunning) recoveryGate.wait();
                    }
                    if (!desiredRunning) break;
                    reconnectDelay = RECONNECT_MIN_MS;
                    TransportSettings.configure(this, transportPolicy);
                    continue;
                }
                if (!awaitUnderlyingNetworkIfNeeded()) {
                    break;
                }
                ensureFailClosedVpnInterface();
                long attemptNetworkGeneration = underlyingChangeGeneration.get();
                long attemptSleepSignal = sleepRecoverySignals.get();
                TransportPolicy.Mode requestedMode = QuicLabTransport.mode(this);
                ProtocolRecovery.Mode protocolMode = TransportSettings.protocolMode(this);
                boolean mbd3Mode = protocolRecovery.useMbd3(protocolMode, attemptNetworkGeneration);
                TransportPolicy.Path path = transportPolicy.select(requestedMode,
                        attemptNetworkGeneration, SystemClock.elapsedRealtime());
                boolean immediateHttpsFallback = false, attemptVerified = false, freshAttemptFailed = false;

                updateState(hasConnected ? State.RECOVERING : State.CONNECTING, "");
                boolean prepareBoth = raceNext && requestedMode == TransportPolicy.Mode.AUTO && !isScreenAsleep()
                        && raceGate.admit(attemptNetworkGeneration, SystemClock.elapsedRealtime());
                if (mbd3Mode) prepareBoth = false;
                updatePhase(prepareBoth ? "Preparing QUIC and HTTPS…" : (hasConnected ? "Recovering" : "Connecting") + " via " + path + "…");
                try (TransportRace race = TransportCandidates.start(this,
                        networkMonitor == null ? null : networkMonitor.currentNetwork(),
                        prepareBoth,
                        () -> desiredRunning && !stopping.get() && !isScreenAsleep() && underlyingChangeGeneration.get() == attemptNetworkGeneration)) {
                    raceNext = false;
                    path = race.select(path);
                    activeTransport = path.name();
                    Log.i(TAG, "TRANSPORT mode=" + requestedMode + " selected=" + path);
                    if (underlyingChangeGeneration.get() != attemptNetworkGeneration) throw new Exception("Underlying network changed");
                    connectionAttempts.incrementAndGet();
                    if (hasConnected) recoveryAttempts.incrementAndGet();
                    Process process = startCoreTransport(path, mbd3Mode);
                    if (mbd3Carriers != null) path = TransportPolicy.Path.valueOf(activeTransport);
                    attemptVerified = hasConnected = true;
                    if (mbd3Mode) protocolRecovery.verifiedMbd3(attemptNetworkGeneration);
                    if (underlyingChangeGeneration.get() != attemptNetworkGeneration) throw new Exception("Underlying network changed");
                    long connectedAt = SystemClock.elapsedRealtime();
                    transportPolicy.connected(requestedMode, path, attemptNetworkGeneration, connectedAt);
                    clearRecoveryFailuresAfterVerified();

                    labFailureSince = 0;
                    labWarningSent = false;
                    ((NotificationManager) getSystemService(NOTIFICATION_SERVICE))
                            .cancel(LAB_RECOVERY_NOTIFICATION_ID);
                    updateState(State.CONNECTED, "");
                    MBoxEventLog.event(this, "SESSION_VERIFIED_" + path.name());
                    lastSuccessfulConnectionElapsed = SystemClock.elapsedRealtime();
                    updatePhase("Encrypted remote session verified via " + path);
                    updateNotification("Connected via " + path + ": " + ProfileStore.profileName(this));
                    // Check releases off-thread on first authenticated startup too,
                    // including Always-on restores without a visible Activity.
                    ReleaseUpdates.maybeCheck(this);
                    Log.i(TAG, "VPN CONNECTED");

                    // Check core/gateway/HEV at most every 3s except during a probe.
                    boolean plannedFailback = path == TransportPolicy.Path.HTTPS && !isScreenAsleep()
                            && transportPolicy.enabled() && race.lateQuicReady() && process.isAlive()
                            && transportPolicy.preferPreparedQuic(attemptNetworkGeneration);
                    race.close(); // Never keep candidate work alive during the normal connected watch.
                    if (mbd3Carriers != null) {
                        // Core owns authenticated candidate selection and logical recovery.
                        // Do not destroy the process merely because a gateway died.
                        plannedFailback = false;
                        while (desiredRunning && process.isAlive()) {
                            long since = mbd3RecoverySince;
                            if (ProtocolRecovery.expired(since, SystemClock.elapsedRealtime()) && mbd3RecoverySince == since && state == State.RECOVERING) {
                                MBoxEventLog.event(this, "MBD3_RECOVERY_ELAPSED_LIMIT");
                                updateState(State.RECOVERING, "");
                                process.destroy();
                                break;
                            }
                            Network network = networkMonitor == null ? connectivityManager.getActiveNetwork() : networkMonitor.currentNetwork();
                            Mbd3Carriers carriers = mbd3Carriers;
                            if (carriers == null) break;
                            if (network == null) { carriers.close(); process.destroy(); break; }
                            if (carriers.refresh(network, !isScreenAsleep())) {
                                updateState(State.RECOVERING, "");
                                updatePhase("Refreshing protected carrier gateways…");
                                int pid = corePid;
                                if (pid > 0) try { android.os.Process.sendSignal(pid, OsConstants.SIGUSR1); }
                                catch (RuntimeException ignored) { }
                            }
                            if (!TProxyService.TProxyIsRunning()) throw new Exception("HEV tun2socks terminated");
                            if (process.waitFor(3, TimeUnit.SECONDS)) break;
                        }
                    } else try (QuicFailback failback = new QuicFailback(this, transportPolicy,
                            requestedMode, path, attemptNetworkGeneration)) {
                        while (!plannedFailback && desiredRunning && process.isAlive()) {
                            if (underlyingChangeGeneration.get() != attemptNetworkGeneration) {
                                throw new Exception("Underlying network changed");
                            }
                            if (quicLabTransport != null && !quicLabTransport.isAlive()) {
                                throw new Exception("QUIC gateway terminated");
                            }
                            if (!TProxyService.TProxyIsRunning()) {
                                throw new Exception("HEV tun2socks terminated");
                            }
                            if (failback.tick(networkMonitor, connectedAt)) {
                                plannedFailback = true;
                                break;
                            }
                            // A 3s watch can miss a successful 5s probe at t=6s.
                            // Poll faster only during the short-lived probe.
                            if (failback.probeInFlight()) {
                                if (process.waitFor(250, TimeUnit.MILLISECONDS)) break;
                            } else if (process.waitFor(3, TimeUnit.SECONDS)) break;
                        }
                    }
                    if (!desiredRunning) break;
                    if (plannedFailback && process == mbox && underlyingChangeGeneration.get() == attemptNetworkGeneration) {
                        updateState(State.RECOVERING, "");
                        updatePhase("QUIC reachable; verifying new encrypted session…");
                        Log.i(TAG, "TRANSPORT mode=AUTO code=FAILBACK_REQUESTED");
                        MBoxEventLog.event(this, "FAILBACK_REQUESTED");
                        cleanupCoreTransport(); // Deliberately retain TUN + HEV.
                        if (SystemClock.elapsedRealtime() - connectedAt >= STABLE_CONNECTION_MS)
                            reconnectDelay = RECONNECT_MIN_MS;
                        continue;
                    }
                    int code = process.isAlive() ? -1 : process.exitValue();
                    long connectedFor = SystemClock.elapsedRealtime() - connectedAt;
                    if (connectedFor >= STABLE_CONNECTION_MS) {
                        reconnectDelay = RECONNECT_MIN_MS;
                    }
                    if (!desiredRunning || process != mbox) {
                        break;
                    }

                    boolean expectedNetworkRestart = underlyingChangeGeneration.get() != attemptNetworkGeneration;
                    if (!expectedNetworkRestart) Log.e(TAG, "MBox core exited unexpectedly: " + code);
                    // Journal before cleanup; a zero exit while desiredRunning is
                    // not success. Network/profile restarts are not path failures.
                    MBoxEventLog.event(this, expectedNetworkRestart ? "CORE_EXIT_NETWORK_CHANGE"
                            : (code == 0 ? "CORE_EXIT_UNEXPECTED_ZERO" : "CORE_EXIT_ERROR"));

                    // Keep TUN+HEV installed while the outer transport is down.
                    cleanupCoreTransport();
                    if (!desiredRunning) {
                        break;
                    }
                    markLabUnavailable();
                    updateState(State.RECOVERING, "MBox core завершился: " + code);
                    updatePhase("Core exited; restarting transport…");
                    if (!mbd3Mode && !expectedNetworkRestart && underlyingChangeGeneration.get() == attemptNetworkGeneration)
                        immediateHttpsFallback = transportPolicy.failed(requestedMode, path,
                                attemptNetworkGeneration, SystemClock.elapsedRealtime());
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    break;
                } catch (Throwable error) {
                    if (!desiredRunning) {
                        break;
                    }
                    String message = error.getMessage() == null ? error.toString() : error.getMessage();
                    Log.w(TAG, "VPN transport attempt failed: " + MBoxLogSanitizer.sanitize(message));
                    markLabUnavailable();
                    freshAttemptFailed = mbd3Mode && mbox != null && !(error instanceof SecurityException);
                    MBoxEventLog.event(this, "RECOVERY_ATTEMPT_FAILED");
                    updateState(State.RECOVERING, MBoxLogSanitizer.sanitize(message));
                    updatePhase("Connection failed; replacing transport session…");
                    cleanupCoreTransport();
                    if (!mbd3Mode && underlyingChangeGeneration.get() == attemptNetworkGeneration)
                        immediateHttpsFallback = transportPolicy.failed(requestedMode, path,
                                attemptNetworkGeneration, SystemClock.elapsedRealtime());
                }

                if (!desiredRunning) {
                    break;
                }
                maybeNotifyLabRecoveryDelayed();

                boolean underlyingChanged = underlyingChangeGeneration.get() != attemptNetworkGeneration;
                if (!underlyingChanged && networkMonitor != null && networkMonitor.currentNetwork() == null) {
                    underlyingChanged = true;
                }
                raceNext = attemptVerified || (hasConnected && underlyingChanged);
                if (underlyingChanged) {
                    reconnectDelay = RECONNECT_MIN_MS;
                    if (!awaitUnderlyingNetworkIfNeeded()) {
                        break;
                    }
                    Log.i(TAG, "RECONNECT reason=underlying_network immediate=true");
                    continue;
                }

                if (terminalFailure) continue;
                if (freshAttemptFailed && !attemptVerified && !isScreenAsleep()
                        && protocolRecovery.failedFresh(protocolMode, attemptNetworkGeneration)) {
                    MBoxEventLog.event(this, "MBD3_FALLBACK_MBD2");
                    TransportSettings.configure(this, transportPolicy);
                    raceNext = false;
                    // Use the ordinary capped retry/backoff below, not another supervisor.
                }
                if (immediateHttpsFallback) {
                    // Preserve backoff across a failed QUIC/HTTPS cycle;
                    // try HTTPS immediately without resetting the next cycle's delay.
                    Log.i(TAG, "TRANSPORT mode=AUTO code=QUIC_FAILED failover=HTTPS cooldown_ms="
                            + transportPolicy.lastDelay());
                    updatePhase("QUIC unavailable; switching to HTTPS…");
                    continue;
                }

                // Screen-off network restrictions are not proof-of-failure
                // attempts. Make one bounded attempt, then wait for wake/network
                // change, Doze-exit or coarse timed retry; never wake the CPU.
                if (isScreenAsleep()) {
                    deferLabRetryDuringSleep(attemptNetworkGeneration, attemptSleepSignal);
                    reconnectDelay = RECONNECT_MIN_MS;
                    continue;
                }

                // Count complete failed cycles, not individual transport attempts.
                // Network loss and sleeping devices are handled above without charging it.
                boolean wasDegraded = recoveryBudget.exhausted();
                int failedCycles = recoveryBudget.recordFailedCycle();
                Log.i(TAG, "RECOVERY failed_cycles=" + failedCycles + "/" + RecoveryBudget.MAX_FAILURES);
                if (!getSharedPreferences(STATE_PREFS, MODE_PRIVATE).edit()
                        .putInt(PREF_FAILED_CYCLES, failedCycles).commit()) {
                    Log.w(TAG, "Could not persist recovery budget");
                }
                if (recoveryBudget.exhausted()) {
                    // The warning threshold never stops automatic recovery.
                    // Keep TUN/HEV installed and use the capped jittered backoff.
                    reconnectDelay = RECONNECT_MAX_MS;
                    if (!wasDegraded) notifyDegradedRecovery();
                }

                long actualDelay = jitteredReconnectDelay(reconnectDelay);
                // The grace timer controls warnings only, never retry eligibility.
                updatePhase("Retry after " + CoreDiagnostics.formatDelay(actualDelay) + "…");
                Log.i(TAG, "RECONNECT base=" + reconnectDelay + "ms actual=" + actualDelay + "ms");

                try {
                    awaitRetryDelay(actualDelay, attemptNetworkGeneration, attemptSleepSignal);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    break;
                }

                if (underlyingChangeGeneration.get() != attemptNetworkGeneration || recoveryBudget.failures() == 0)
                    reconnectDelay = RECONNECT_MIN_MS;
                else
                    reconnectDelay = Math.min(reconnectDelay * 2, RECONNECT_MAX_MS);
            }
        } catch (Throwable fatal) {
            if (desiredRunning) {
                String message = fatal.getMessage() == null ? fatal.toString() : fatal.getMessage();
                Log.e(TAG, "Fail-closed VPN interface failed: " + MBoxLogSanitizer.sanitize(message));
                updateState(State.FAILED, MBoxLogSanitizer.sanitize(message));
                updateNotification("VPN failed closed: " + MBoxLogSanitizer.sanitize(CoreDiagnostics.safeMessage(fatal)));
            }
        } finally {
            cleanupCoreTransport();
            synchronized (this) {
                if (Thread.currentThread() == supervisor) {
                    supervisor = null;
                }
            }

            if (!desiredRunning && !stopping.get()) {
                cleanupAllTransport();
                updateState(State.STOPPED, "");
                logStoppedOnce();
                stopForeground(STOP_FOREGROUND_REMOVE);
                stopSelf();
            }
        }
    }
    private void clearRecoveryFailuresAfterVerified() {
        if (recoveryBudget.failures() == 0) return;
        recoveryBudget.verified();
        if (!getSharedPreferences(STATE_PREFS, MODE_PRIVATE).edit()
                .putInt(PREF_FAILED_CYCLES, 0).commit()) {
            Log.w(TAG, "Could not persist verified recovery counter reset");
        }
    }

    private boolean awaitUnderlyingNetworkIfNeeded() {
        UnderlyingNetworkMonitor monitor = networkMonitor;
        if (monitor == null || monitor.currentNetwork() != null) {
            return desiredRunning;
        }

        updateState(State.DISCONNECTED, "Ожидание физической сети");
        updatePhase("Waiting for physical Wi-Fi/mobile network…");
        Log.i(TAG, "NET stage=NETWORK code=WAIT_UNDERLYING");

        Network network;
        try {
            if (!labWarningSent) {
                markLabUnavailable();
                long remaining = labFailureWindowMs() -
                        (SystemClock.uptimeMillis() - labFailureSince);
                network = remaining > 0 ? monitor.awaitUsableNetwork(remaining) : null;
                if (network == null && desiredRunning && !stopping.get()) {
                    maybeNotifyLabRecoveryDelayed();
                    // No network: sleep on connectivity events, never terminate
                    // the supervisor or open another physical socket.
                    network = monitor.awaitUsableNetwork();
                }
            } else {
                network = monitor.awaitUsableNetwork();
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return false;
        }
        if (!desiredRunning || network == null) {
            return false;
        }

        updatePhase("Physical network available; selecting transport…");
        Log.i(TAG, "NET stage=NETWORK code=UNDERLYING_AVAILABLE");
        return true;
    }

    static int recoveryGraceMinutes(Context context) {
        int minutes = context.getSharedPreferences(LAB_RECOVERY_PREFS, MODE_PRIVATE)
                .getInt(LAB_RECOVERY_MINUTES_KEY, LAB_DEFAULT_GRACE_MINUTES);
        return minutes == 1 || minutes == 5 || minutes == 15 || minutes == 30
                ? minutes : LAB_DEFAULT_GRACE_MINUTES;
    }

    static void setRecoveryGraceMinutes(Context context, int minutes) {
        if (minutes != 1 && minutes != 5 && minutes != 15 && minutes != 30)
            throw new IllegalArgumentException("Invalid recovery grace");
        context.getSharedPreferences(LAB_RECOVERY_PREFS, MODE_PRIVATE).edit()
                .putInt(LAB_RECOVERY_MINUTES_KEY, minutes).apply();
    }

    private long labFailureWindowMs() {
        return recoveryGraceMinutes(this) * 60_000L;
    }

    private void markLabUnavailable() {
        if (labFailureSince == 0) labFailureSince = SystemClock.uptimeMillis();
    }
    private boolean labDeadlineExceeded() {
        return labFailureSince != 0 &&
                SystemClock.uptimeMillis() - labFailureSince >= labFailureWindowMs();
    }
    private boolean isScreenAsleep() {
        PowerManager power = (PowerManager) getSystemService(POWER_SERVICE);
        return power != null && !power.isInteractive();
    }

    // Wait on the same event gate as sleep recovery. No new timer or thread;
    // a network change, manual retry, wake or stop can interrupt the backoff.
    private void awaitRetryDelay(long delay, long generation, long signal) throws InterruptedException {
        long start = SystemClock.uptimeMillis();
        synchronized (sleepRecoveryGate) {
            while (desiredRunning && !stopping.get() && !terminalFailure
                    && generation == underlyingChangeGeneration.get()
                    && signal == sleepRecoverySignals.get()) {
                long left = delay - (SystemClock.uptimeMillis() - start);
                if (left <= 0) break;
                sleepRecoveryGate.wait(left);
            }
        }
    }

    private void deferLabRetryDuringSleep(long networkGeneration, long attemptSleepSignal) throws InterruptedException {
        MBoxEventLog.event(this, "RECOVERY_DEFERRED_SLEEP");
        updateState(State.RECOVERING, "Устройство спит; VPN ожидает восстановления");
        updatePhase("Recovery deferred while screen is off");
        synchronized (sleepRecoveryGate) {
            long start = SystemClock.uptimeMillis();
            while (desiredRunning && !stopping.get() && isScreenAsleep()
                    && networkGeneration == underlyingChangeGeneration.get()
                    && attemptSleepSignal == sleepRecoverySignals.get()) {
                long left = LAB_SLEEP_RETRY_MS - (SystemClock.uptimeMillis() - start);
                if (left <= 0) break;
                sleepRecoveryGate.wait(left);
            }
        }
        if (desiredRunning && !isScreenAsleep())
            MBoxEventLog.event(this, "RECOVERY_RESUMED_WAKE");
    }

    private void recoveryNotification(String title, String message) {
        NotificationManager manager = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (manager == null) return;
        try {
            manager.createNotificationChannel(new NotificationChannel("mbox-recovery",
                    UiLanguage.text(this, "MBox recovery warnings", "Предупреждения о восстановлении MBox"),
                    NotificationManager.IMPORTANCE_DEFAULT));
            manager.notify(LAB_RECOVERY_NOTIFICATION_ID, new Notification.Builder(this, "mbox-recovery")
                    .setSmallIcon(R.drawable.ic_mbox_tile)
                    .setContentTitle(title).setContentText(message)
                    .setContentIntent(notificationOpenIntent()).setAutoCancel(true).build());
        } catch (RuntimeException unavailable) {
            Log.w(TAG, "Recovery notification unavailable");
        }
    }
    private void notifyDegradedRecovery() {
        MBoxEventLog.event(this, "RECOVERY_DEGRADED");
        recoveryNotification("MBox VPN", UiLanguage.text(this,
                RecoveryBudget.MAX_FAILURES + " recovery cycles failed. Automatic recovery continues.",
                "Неудачных циклов восстановления: " + RecoveryBudget.MAX_FAILURES + ". Автовосстановление продолжается."));
    }

    private void maybeNotifyLabRecoveryDelayed() {
        if (!desiredRunning || stopping.get() || terminalFailure || labWarningSent
                || !labDeadlineExceeded()) return;
        labWarningSent = true;
        MBoxEventLog.event(this, "RECOVERY_GRACE_EXPIRED");
        int minutes = recoveryGraceMinutes(this);
        recoveryNotification(UiLanguage.text(this, "MBox: no connection", "MBox: нет соединения"),
                UiLanguage.text(this,
                        "No connection for " + minutes + " min. Auto recovery continues.",
                        "Нет связи " + minutes + " мин. Автовосстановление продолжается."));
    }

    private void requestSwitch(String action, Intent request) {
        if (!desiredRunning || stopping.get() || !switching.compareAndSet(false, true)) return;
        updateState(State.SWITCHING, "");
        updateNotification("Switching MBox profile…");
        String id = request == null ? null : request.getStringExtra(EXTRA_PROFILE_ID);
        int index = request == null ? -1 : request.getIntExtra(EXTRA_PROFILE_INDEX, -1);
        new Thread(() -> {
            try {
                synchronized (this) {
                    if (!desiredRunning || stopping.get()) return;
                    // startCoreTransport() uses the same lock; don't replace
                    // encrypted credentials while its runtime snapshot is made.
                    if (ACTION_SWITCH_DIRECT.equals(action)) DirectProfiles.activate(this, id);
                    else SubscriptionStore.selectEndpoint(this, id, index);
                }
                if (!desiredRunning || stopping.get()) return;
                protocolRecovery.reset();
                recoveryBudget.manualRetry();
                terminalFailure = false;
                labFailureSince = 0;
                labWarningSent = false;
                getSharedPreferences(STATE_PREFS, MODE_PRIVATE).edit()
                        .putBoolean(PREF_TERMINAL_FAILURE, false)
                        .putInt(PREF_FAILED_CYCLES, 0).commit();
                synchronized (recoveryGate) { recoveryGate.notifyAll(); }
                beginSupervisorIfNeeded();
                MBoxEventLog.event(this, "PROFILE_SWITCH_REQUESTED");
                updateState(State.RECOVERING, "");
                updatePhase("Switching authenticated profile…");
                markLabUnavailable();
                underlyingChangeGeneration.incrementAndGet();
                synchronized (sleepRecoveryGate) { sleepRecoveryGate.notifyAll(); }
                restartCoreForNetworkChange();
            } catch (Exception error) {
                MBoxEventLog.event(this, "PROFILE_SWITCH_FAILED");
                terminalFailure = true;
                getSharedPreferences(STATE_PREFS, MODE_PRIVATE).edit()
                        .putBoolean(PREF_TERMINAL_FAILURE, true).commit();
                updateState(State.FAILED, "Не удалось переключить профиль; VPN остаётся защищённым");
                updateNotification("MBox: profile switch failed; traffic blocked");
                underlyingChangeGeneration.incrementAndGet();
                restartCoreForNetworkChange();
            } finally { switching.set(false); }
        }, "MBox-profile-switch").start();
    }

    private static long jitteredReconnectDelay(long base) {
        long low = Math.max(1, base * 80 / 100);
        long high = Math.max(low + 1, base * 120 / 100 + 1);
        return ThreadLocalRandom.current().nextLong(low, high);
    }

    private synchronized void restartCoreForNetworkChange() {
        Process process = mbox;
        if (process != null && process.isAlive()) {
            process.destroy();
        }
    }

    private Notification buildVpnNotification(String text) {
        return VpnNotification.build(this, CHANNEL_ID, text, notificationOpenIntent(), notificationStopIntent());
    }

    private void ensureForeground(String text) {
        Notification notification = buildVpnNotification(text);
        if (android.os.Build.VERSION.SDK_INT >= 34) {
            startForeground(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_SYSTEM_EXEMPTED);
        } else {
            startForeground(NOTIFICATION_ID, notification);
        }
    }

    private void updatePhase(String next) {
        // Only fixed, protocol-derived labels; never include endpoints or credential data.
        String safe = MBoxLogSanitizer.sanitize(next);
        if (safe.equals(connectionPhase)) return;
        connectionPhase = safe;
        if (desiredRunning) updateNotification(safe);
        Log.i(TAG, "VPN PHASE " + safe);
    }

    // MBOX_BETA43_RELEASE_UPDATES_FINAL: explicit in-app stop action.
    private PendingIntent notificationStopIntent() {
        Intent stop = new Intent(this, MBoxVpnService.class).setAction(ACTION_STOP);
        return PendingIntent.getService(this, 73, stop,
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private PendingIntent notificationOpenIntent() {
        Intent openApp = new Intent(this, MainActivity.class)
                .setAction(ACTION_OPEN_STATUS)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        return PendingIntent.getActivity(this, 0, openApp,
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private void updateNotification(String text) { notifications.submit(text); }
    private void publishNotification(String text) {
        if (!desiredRunning || stopping.get()) return;
        if (state == State.CONNECTED) text = "Connected via " + activeTransport + ": " + ProfileStore.profileName(this);
        Notification notification = buildVpnNotification(text);
        ((NotificationManager) getSystemService(NOTIFICATION_SERVICE))
                .notify(NOTIFICATION_ID, notification);
    }

    private void updateState(State newState, String error) {
        State previous = state;
        state = newState;
        if (previous != newState) MBoxEventLog.event(this, "VPN_STATE_" + newState.name());
        lastError = MBoxLogSanitizer.sanitize(error);
        MBoxTileService.requestRefresh(this);
    }

    private synchronized Process startCoreTransport(TransportPolicy.Path path, boolean mbd3Mode) throws Exception {
        cleanupCoreTransport();
        long attemptDeadline = SystemClock.elapsedRealtime() + (mbd3Mode ? 30_000L : 5_000L);

        if (!desiredRunning) {
            throw new InterruptedException("VPN stopped");
        }

        updatePhase("Checking imported MBox profile…");
        if (!ProfileStore.configFile(this).isFile()) {
            throw new Exception("Профиль MBox не импортирован");
        }

        String mboxBinary = getApplicationInfo().nativeLibraryDir + "/libmbox.so";
        Log.i(TAG, "MBox binary: " + mboxBinary);

        String endpointHost = ProfileStore.transportHost(this);
        String endpointUrl = ProfileStore.transportUrl(this);
        boolean networkDebug = ProfileStore.networkDebug(this);
        boolean quicLabMode = !mbd3Mode && path == TransportPolicy.Path.QUIC;
        if (quicLabMode && !QuicLabTransport.configured(this)) {
            throw new SecurityException("QUIC is not configured in the imported profile");
        }
        String httpStack = ProfileStore.androidHttpStack(this);
        if ((!mbd3Mode || QuicLabTransport.mode(this) != TransportPolicy.Mode.QUIC) && !quicLabMode && !"cronet".equals(httpStack)) {
            throw new SecurityException("Android VPN requires Cronet fail-closed transport; Go HTTP is diagnostic-only");
        }
        List<String> endpointAddresses = new ArrayList<>();
        if (networkDebug && !quicLabMode) {
            endpointAddresses = resolveEndpointAddresses(endpointHost);
            MBoxDnsDiagnostics.logDnsResult(endpointHost, endpointAddresses, true);
        } else {
            // Avoid an extra resolver query in the normal Cronet persona. Cronet owns
            // DNS/address racing on the explicitly bound physical Network.
            Log.i(TAG, "NET stage=DNS code=DNS_DELEGATED stack=cronet");
        }

        Network underlyingNetwork = networkMonitor != null
                ? networkMonitor.currentNetwork()
                : connectivityManager.getActiveNetwork();
        if (underlyingNetwork == null) {
            throw new Exception("No physical network available for encrypted transport");
        }
        updatePhase(quicLabMode ? "Starting protected QUIC gateway…"
                : "Starting Cronet HTTPS transport…");
        if (mbd3Mode) {
            mbd3Carriers = new Mbd3Carriers(this, endpointUrl, networkDebug, QuicLabTransport.mode(this), TransportSettings.mbd3Failback(this));
            mbd3Carriers.refresh(underlyingNetwork, !isScreenAsleep());
        } else if (quicLabMode) quicLabTransport = new QuicLabTransport(this, underlyingNetwork, attemptDeadline);
        else cronetBridge = CronetBridge.start(this, endpointUrl, underlyingNetwork, networkDebug);
        if (SystemClock.elapsedRealtime() >= attemptDeadline)
            throw new Exception("Local transport exceeded 5-second attempt");
        updatePhase("Local transport ready; preparing encrypted MBox session…");

        CountDownLatch coreReady = new CountDownLatch(1);
        CountDownLatch remoteVerified = new CountDownLatch(1);
        // Persisted PSK stays Keystore-encrypted; plaintext exists only until
        // the core loads it. try-with-resources covers every failure path.
        try (ProfileStore.RuntimeMaterialization runtimeProfile = ProfileStore.materializeRuntimeConfig(this)) {
            if (quicLabMode) QuicLabTransport.rewriteRuntimeConfig(runtimeProfile.configFile);
            ProcessBuilder processBuilder = new ProcessBuilder(
                    mboxBinary, "-config", runtimeProfile.configFile.getAbsolutePath())
                    .redirectErrorStream(true);
            if (AppRuntime.udpLabEnabled(this)) {
                // Go requires a second explicit gate for lab-only UDP.
                processBuilder.environment().put("MBOX_DEVELOPER_MODE", "1");
            }
            if (!endpointAddresses.isEmpty()) {
                processBuilder.environment().put("MBOX_CONNECT_ADDRS", String.join(",", endpointAddresses));
                processBuilder.environment().put("MBOX_CONNECT_IP", endpointAddresses.get(0));
            }
            if (quicLabTransport != null) {
                processBuilder.environment().put("MBOX_QUIC_UNIX", quicLabTransport.unixPath());
                if (!mbd3Mode && TransportSettings.datagramsEnabled(this)) { processBuilder.environment().put("MBOX_DATAGRAM", "1"); datagramState = "requested"; }
            }
            if (cronetBridge != null) {
                processBuilder.environment().put("MBOX_HTTP_BRIDGE_ADDR", cronetBridge.address());
                processBuilder.environment().put("MBOX_HTTP_BRIDGE_TOKEN", cronetBridge.token());
                // The on-demand idle policy is Android opt-in; a desktop/CLI
                // Go client retains the legacy always-on health behavior.
                processBuilder.environment().put("MBOX_PASSIVE_HTTPS", "1");
            }
            processBuilder.environment().put("MBOX_UDP_MODE", TransportSettings.udpMode(this).name().toLowerCase(java.util.Locale.ROOT));
            processBuilder.environment().put("MBOX_DEVICE_ID", ProfileStore.installationDeviceId(this));
            processBuilder.environment().put("MBOX_PROTOCOL", mbd3Mode ? "MBD3" : "MBD2");
            if (mbd3Mode) {
                processBuilder.environment().put("MBOX_MBD3_CARRIERS", mbd3Carriers.path());
                if (TransportSettings.datagramsEnabled(this)) processBuilder.environment().put("MBOX_DATAGRAM", "1");
            }
            updatePhase("Starting MBox core and remote authentication…");
            if (SystemClock.elapsedRealtime() >= attemptDeadline)
                throw new Exception("MBox core startup exceeded 5-second attempt");
            Process process = processBuilder.start();
            mbox = process;
            activeProtocol = mbd3Mode ? "MBD3" : "MBD2";
            MBoxEventLog.event(this, mbd3Mode ? "CORE_STARTED_MBD3" : "CORE_STARTED_MBD2");
            CoreDiagnostics diagnostics = new CoreDiagnostics();
            coreDiagnostics = diagnostics;
            new Thread(() -> readCoreLog(process, coreReady, remoteVerified, diagnostics), "MBox-log").start();
            waitForCore(process, coreReady, attemptDeadline);
            updateState(State.VERIFYING, "");
            updatePhase("Checking authenticated remote " + path + " response…");
            waitForRemoteVerification(process, remoteVerified, attemptDeadline);
            if (!desiredRunning) {
                throw new InterruptedException("VPN stopped");
            }
            return process;
        }
    }

    private List<String> resolveEndpointAddresses(String host) throws Exception {
        ConnectivityManager manager = connectivityManager != null ? connectivityManager
                : (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
        Network network = networkMonitor != null ? networkMonitor.currentNetwork() : manager.getActiveNetwork();
        return MBoxDnsDiagnostics.resolveEndpointAddresses(network, host);
    }

    private void readCoreLog(Process process, CountDownLatch ready, CountDownLatch verified, CoreDiagnostics diagnostics) {
        String verifiedMbd3Path = null;
        long verifiedMbd3Generation = 0;
        Mbd3EventDiagnostics mbd3Events = new Mbd3EventDiagnostics(event -> MBoxEventLog.event(this, event));
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(process.getInputStream()))) {
            String line;
            while ((line = reader.readLine()) != null) {
                // A fatal marker can arrive after Process.waitFor() returned.
                // Keep its fixed reason even if cleanup has already detached it.
                String fatalEvent = CoreExitReason.eventLabel(line);
                if (fatalEvent != null) { CoreDiagnostics.lastFatal = fatalEvent; MBoxEventLog.event(this, fatalEvent); }
                String buildEvent = diagnostics.acceptBuild(line);
                if (buildEvent != null) { MBoxEventLog.event(this, buildEvent); continue; }
                String resourceEvent = CoreDiagnostics.resourceEvent(line, "CORE");
                if (resourceEvent != null) { if (process == mbox) MBoxEventLog.event(this, resourceEvent); continue; }
                if (diagnostics.acceptStats(line, SystemClock.elapsedRealtime())) continue;
                String httpEvent = CoreDiagnostics.httpFailure(line);
                if (httpEvent != null) { MBoxEventLog.event(this, httpEvent); continue; }
                int reported = CoreDiagnostics.parseCorePid(line);
                if (reported > 0) {
                    if (process == mbox) corePid = reported;
                    continue;
                }
                if (process == mbox && desiredRunning) {
                    if (line.endsWith("DATAGRAM code=ACTIVE")) {
                        datagramState = "active";
                        MBoxEventLog.event(this, "DATAGRAM_ACTIVE");
                    } else if (line.endsWith("DATAGRAM code=STREAMS_FALLBACK")) {
                        boolean strict = TransportSettings.udpMode(this) == TransportSettings.UdpMode.DATAGRAMS;
                        datagramState = strict ? "unavailable (DATAGRAM-only)" : "streams fallback";
                        MBoxEventLog.event(this, strict ? "DATAGRAM_UNAVAILABLE_STRICT" : "DATAGRAM_FALLBACK");
                    }
                }
                // Keep each authenticated liveness event out of verbose logcat.
                if (process == mbox && desiredRunning && mbd3Carriers != null) {
                    mbd3Events.accept(line, SystemClock.elapsedRealtime());
                    if (line.contains("NET stage=MBD3 code=CARRIER_LOST")) {
                        if (mbd3RecoverySince == 0) mbd3RecoverySince = SystemClock.elapsedRealtime();
                        updateState(State.RECOVERING, "");
                        updatePhase("MBD3 recovering authenticated carrier…");
                    } else if (line.contains("NET stage=MBD3 code=PATH_VERIFIED path=")) {
                        String marker = line.substring(line.indexOf("code=PATH_VERIFIED path=") + "code=PATH_VERIFIED path=".length());
                        String[] parts = marker.split(" generation=", 2);
                        verifiedMbd3Path = null;
                        if (parts.length == 2 && (parts[0].equals("QUIC") || parts[0].equals("HTTPS"))) {
                            try { verifiedMbd3Generation = Long.parseLong(parts[1]); verifiedMbd3Path = parts[0]; }
                            catch (NumberFormatException ignored) { }
                        }
                    } else if (line.endsWith("NET stage=MBD3 code=RESUME_REJECT_BUDGET")) {
                        MBoxEventLog.event(this, "MBD3_RESUME_REJECT_BUDGET");
                    } else if (line.contains("NET stage=MBD3 code=RECOVERY_EXHAUSTED")) {
                        mbd3Events.exhausted(SystemClock.elapsedRealtime());
                        MBoxEventLog.event(this, "MBD3_RECOVERY_EXHAUSTED");
                        updatePhase("MBD3 resume budget exhausted; restarting session…");
                        // The core exits with HEALTH; the existing supervisor
                        // cleans it up and opens a fresh MBD3 session with backoff.
                        // Never set the persistent profile-switch failure lock here.
                    }
                }
                if (CoreDiagnostics.healthVerified(line)) {
                    Mbd3Carriers carriers = mbd3Carriers;
                    if (process == mbox && desiredRunning && carriers != null) {
                        Network current = networkMonitor == null ? connectivityManager.getActiveNetwork() : networkMonitor.currentNetwork();
                        boolean valid = verifiedMbd3Path != null && carriers.verified(verifiedMbd3Path, verifiedMbd3Generation, current);
                        if (!valid || terminalFailure || stopping.get() || switching.get()) continue;
                        mbd3RecoverySince = 0;
                        mbd3Events.verified(verifiedMbd3Path, verifiedMbd3Generation);
                        activeTransport = verifiedMbd3Path;
                        verifiedMbd3Path = null;
                        if (verified.getCount() == 0) {
                            if (state != State.CONNECTED) {
                                lastSuccessfulConnectionElapsed = SystemClock.elapsedRealtime();
                                labFailureSince = 0;
                                labWarningSent = false;
                                ((NotificationManager) getSystemService(NOTIFICATION_SERVICE)).cancel(LAB_RECOVERY_NOTIFICATION_ID);
                            }
                            updateState(State.CONNECTED, "");
                            updatePhase("Encrypted remote session verified via " + activeTransport);
                            updateNotification("Connected via " + activeTransport + ": " + ProfileStore.profileName(this));
                        }
                    }
                    // The supervisor owns the final verified/connected phase. Later
                    // in-core session renewals must not regress it to startup labels.
                    verified.countDown();
                    continue;
                }
                if (verified.getCount() != 0 && process == mbox && desiredRunning) {
                    if (line.contains("NET stage=MBOX_OPEN code=MBOX_OPEN_OK")) {
                        updatePhase("Remote MBox session opened; checking Noise…");
                    } else if (line.contains("NET stage=NOISE code=NOISE_OK")) {
                        updatePhase("Noise authenticated; starting local SOCKS…");
                    }
                }
                Log.i(TAG, "core: " + MBoxLogSanitizer.sanitize(line));
                if (line.contains("SOCKS listening on")) {
                    if (verified.getCount() != 0 && process == mbox && desiredRunning) {
                        updatePhase("Local SOCKS ready; verifying remote heartbeat…");
                    }
                    ready.countDown();
                }
            }
        } catch (Exception error) {
            if (!cleaning && desiredRunning && process == mbox) {
                Log.w(TAG, "core log reader stopped: " + MBoxLogSanitizer.sanitize(error.toString()));
            }
        } finally {
            mbd3Events.ended(SystemClock.elapsedRealtime());
            MBoxEventLog.event(this, "CORE_LOG_END");
        }
    }

    private void waitForCore(Process process, CountDownLatch ready, long deadline) throws Exception {
        while (SystemClock.elapsedRealtime() < deadline) {
            maybeNotifyLabRecoveryDelayed();
            if (!desiredRunning) {
                throw new InterruptedException("VPN stopped");
            }
            if (ready.await(Math.min(200, Math.max(1, deadline - SystemClock.elapsedRealtime())), TimeUnit.MILLISECONDS)) {
                return;
            }
            if (!process.isAlive()) {
                throw new Exception("MBox core завершился до запуска SOCKS");
            }
        }
        throw new Exception("MBox core not ready within 5-second attempt");
    }

    private void waitForRemoteVerification(Process process, CountDownLatch verified, long deadline) throws Exception {
        while (SystemClock.elapsedRealtime() < deadline) {
            maybeNotifyLabRecoveryDelayed();
            if (!desiredRunning) throw new InterruptedException("VPN stopped");
            if (verified.await(Math.min(200, Math.max(1, deadline - SystemClock.elapsedRealtime())), TimeUnit.MILLISECONDS)) return;
            if (!process.isAlive()) throw new Exception("MBox core exited before remote verification");
            if (quicLabTransport != null && !quicLabTransport.isAlive()) {
                throw new Exception("QUIC gateway exited before remote verification");
            }
        }
        throw new Exception("Remote MBox session not verified within 5-second attempt");
    }

    private void requestStop() {
        if (!stopping.compareAndSet(false, true)) return;
        desiredRunning = false;
        synchronized (sleepRecoveryGate) { sleepRecoveryGate.notifyAll(); }
        updateState(State.STOPPING, "");
        MBoxEventLog.event(this, "VPN_STOP_REQUESTED");
        // Never wait for child processes, Cronet or HEV on Android's main thread.
        new Thread(() -> {
            try {
                setDesiredRunning(false);
                Thread thread;
                synchronized (this) { thread = supervisor; }
                if (thread != null) thread.interrupt();
                cleanupAllTransport();
                updateState(State.STOPPED, "");
                MBoxEventLog.event(this, "VPN_STOPPED");
                logStoppedOnce();
                stopForeground(STOP_FOREGROUND_REMOVE);
                stopSelf();
            } catch (Throwable failure) {
                Log.e(TAG, "VPN shutdown failed", failure);
                MBoxEventLog.event(this, "VPN_STOP_ERROR");
                updateState(State.FAILED, "VPN shutdown failed");
            }
        }, "MBox-async-stop").start();
    }

    private synchronized void ensureFailClosedVpnInterface() throws Exception {
        if (tun != null && TProxyService.TProxyIsRunning()) {
            return;
        }
        if (tun == null) {
            Builder builder = new Builder()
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
            tun = builder.establish();
            if (tun == null) {
                throw new Exception("Android не создал fail-closed VPN TUN");
            }
            MBoxEventLog.event(this, "VPN_TUN_ESTABLISHED");
        }

        File hevConfig = new File(getFilesDir(), "hev.yml");
        try (FileOutputStream out = new FileOutputStream(hevConfig, false)) {
            out.write(AppRuntime.hevConfig().getBytes(StandardCharsets.UTF_8));
            out.getFD().sync();
        }
        if (!TProxyService.TProxyIsRunning() && !TProxyService.TProxyStartService(hevConfig.getAbsolutePath(), tun.getFd())) {
            // Keep the TUN descriptor installed on failure. With the full-route
            // VPN still active packets are dropped/blocked rather than falling
            // back to the physical network.
            throw new Exception("HEV tun2socks не запустился; TUN оставлен fail-closed");
        }
        if (android.os.Build.VERSION.SDK_INT >= 29) {
            Log.i(TAG, "VPN MODE always_on=" + isAlwaysOn() + " lockdown=" + isLockdownEnabled());
        } else if (android.os.Build.VERSION.SDK_INT >= 24) {
            Log.i(TAG, "VPN MODE always_on=" + isAlwaysOn());
        }
        Log.i(TAG, "VPN FAIL_CLOSED_TUN_READY");
    }

    private synchronized void cleanupCoreTransport() {
        datagramState = "off";
        cleaning = true;
        try {
            corePid = 0;
            mbd3RecoverySince = 0;
            activeProtocol = "";
            Process process = mbox;
            mbox = null;
            if (process != null && process.isAlive()) {
                MBoxEventLog.event(this, "CORE_STOP_REQUESTED");
                process.destroy();
                try {
                    if (!process.waitFor(2, TimeUnit.SECONDS)) {
                        process.destroyForcibly();
                    }
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                    process.destroyForcibly();
                }
            }

            Mbd3Carriers carriers = mbd3Carriers;
            mbd3Carriers = null;
            if (carriers != null) carriers.close();
            CronetBridge bridge = cronetBridge;
            cronetBridge = null;
            if (bridge != null) {
                try {
                    bridge.close();
                } catch (Throwable error) {
                    Log.w(TAG, "Cronet bridge stop failed", error);
                }
            }
            if (quicLabTransport != null) {
                try { quicLabTransport.close(); }
                catch (Throwable error) { Log.w(TAG, "QUIC laboratory stop failed", error); }
                quicLabTransport = null;
            }
        } finally {
            cleaning = false;
        }
    }

    private synchronized void cleanupAllTransport() {
        cleanupCoreTransport();
        try {
            if (TProxyService.TProxyIsRunning()) {
                TProxyService.TProxyStopService();
            }
        } catch (Throwable error) {
            Log.w(TAG, "HEV stop failed", error);
        }
        try {
            if (tun != null) {
                tun.close();
                MBoxEventLog.event(this, "VPN_TUN_CLOSED");
            }
        } catch (Exception ignored) {
            MBoxEventLog.event(this, "VPN_TUN_CLOSE_ERROR");
        }
        tun = null;
        activeTransport = "";
        connectionPhase = "";
    }

    private void logStoppedOnce() {
        if (stoppedLogged.compareAndSet(false, true)) {
            Log.i(TAG, "VPN STOPPED");
        }
    }

    @Override
    public void onDestroy() {
        Log.i(TAG, "VPN LIFECYCLE onDestroy");
        desiredRunning = false;
        if (resources != null) resources.close();
        Thread thread;
        synchronized (this) {
            thread = supervisor;
        }
        if (thread != null) {
            thread.interrupt();
        }
        // Android calls onDestroy on its main thread. Cleanup stays on the
        // same single stop worker; never join subprocesses on the UI thread.
        if (!stopping.get()) requestStop();
        if (networkMonitor != null) {
            networkMonitor.close();
            networkMonitor = null;
        }
        if (wakeReceiver != null) {
            try { unregisterReceiver(wakeReceiver); }
            catch (IllegalArgumentException ignored) { }
            wakeReceiver = null;
        }
        super.onDestroy();
    }

    @Override
    public void onRevoke() {
        requestStop();
        super.onRevoke();
    }
}
