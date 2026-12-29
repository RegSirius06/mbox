package io.mbox.android;
import android.app.Notification;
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
import java.io.InputStreamReader;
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
    static final String ACTION_RECONNECT = "io.mbox.android.RECONNECT";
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
    private static final String CHANNEL_ID = NotificationSettings.STATUS_CHANNEL;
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
    private static final java.util.concurrent.atomic.AtomicLong connectionAttempts = new AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong recoveryAttempts = new AtomicLong();
    private static volatile long lastSuccessfulConnectionElapsed;
    private final AtomicBoolean stoppedLogged = new AtomicBoolean(true);
    private final AtomicBoolean stopping = new AtomicBoolean();
    private final AtomicBoolean switching = new AtomicBoolean();
    private volatile long labFailureSince;
    private volatile boolean labWarningSent;
    private final Object sleepRecoveryGate = new Object();
    private final MaintenanceAdvice maintenanceAdvice = new MaintenanceAdvice();
    private boolean plannedCarrierChange;
    private void recordCarrierLoss(boolean byUser) {
        UnderlyingNetworkMonitor monitor = networkMonitor;
        if (desiredRunning && !stopping.get() && !switching.get() && monitor != null)
            maintenanceAdvice.failure(this, connectivityManager, monitor, byUser);
    }
    private final AtomicLong sleepRecoverySignals = new AtomicLong();
    private final AtomicLong underlyingChangeGeneration = new AtomicLong();
    private long openingGeneration; // supervisor thread only
    private final AtomicLong lastWakeProbeElapsed = new AtomicLong();
    private final RecoveryBudget recoveryBudget = new RecoveryBudget();
    private volatile long mbd3RecoverySince;
    private static volatile String activeProtocol = "";
    static String getActiveProtocol() { return activeProtocol; }
    private final NotificationCoalescer notifications = new NotificationCoalescer(
            new android.os.Handler(android.os.Looper.getMainLooper())::postDelayed,
            this::notificationText, this::publishNotification, this::notificationDisplayed);
    private final Object recoveryGate = new Object();
    private volatile boolean desiredRunning;
    private volatile boolean terminalFailure;
    private final QuotaRetry quotaRetry = new QuotaRetry();
    private volatile boolean cleaning;
    private volatile Thread supervisor;
    private volatile Process mbox, retiringCore;
    private volatile int corePid;
    private Thread logReader;
    private volatile Mbd3Carriers mbd3Carriers;
    private volatile ParcelFileDescriptor tun;
    private volatile boolean holdTun, released;
    private volatile TransportPolicy.Mode selectedPolicy;
    private volatile String physical = "OTHER";
    private TrafficBridge bridge;
    static volatile String lastFailure = "none";
    static boolean paused() { MBoxVpnService s = instance; return s != null && s.holdTun; }
    static String runningPolicy() {
        MBoxVpnService service = instance;
        return service == null || !service.desiredRunning || service.selectedPolicy == null
                ? "none" : service.selectedPolicy.name();
    }
    private ConnectivityManager connectivityManager;
    private UnderlyingNetworkMonitor networkMonitor;
    private BroadcastReceiver wakeReceiver;
    private static volatile MBoxVpnService instance;
    static boolean hasUpdateService() { return instance != null; }
    static boolean updateLockdownEnabled() {
        MBoxVpnService service = instance;
        return service != null && service.isLockdownEnabled();
    }
    public static State getState() { return state; }
    static boolean retryPaused() {
        MBoxVpnService s = instance;
        return state == State.FAILED && s != null && s.quotaRetry.exhausted() && !s.quotaRetry.limited();
    }
    static void refreshNotificationLanguage() {
        MBoxVpnService service = instance;
        if (service != null && service.desiredRunning && !service.stopping.get())
            service.notifications.submit(state == State.CONNECTED);
    }
    public static String getLastError() { return lastError; }
    public static String getActiveTransport() { return activeTransport; }
    public static String getConnectionPhase() { return connectionPhase; }
    public static long getConnectionAttempts() { return connectionAttempts.get(); }
    public static long getRecoveryAttempts() { return recoveryAttempts.get(); }
    static boolean requestActiveRtt() {
        MBoxVpnService s = instance;
        if (s == null || state != State.CONNECTED || s.stopping.get()) return false;
        Process core = s.mbox;
        int pid = s.corePid;
        if (pid <= 0 || core == null || !core.isAlive() || core != s.mbox) return false;
        try {
            CoreDiagnostics.resetRtt();
            android.os.Process.sendSignal(pid, OsConstants.SIGHUP);
            return true;
        } catch (RuntimeException ignored) { return false; }
    }
    static String pathRtt() { return CoreDiagnostics.pathRtt(); }
    public static long getConnectedForSeconds() {
        long since = lastSuccessfulConnectionElapsed;
        return state == State.CONNECTED && since > 0
                ? Math.max(0, (SystemClock.elapsedRealtime() - since) / 1000) : 0;
    }
    @Override
    public void onCreate() {
        super.onCreate();
        instance = this;
        MBoxEventLog.event(this, "APP_SERVICE_CREATED");
        NotificationManager manager = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        NotificationSettings.ensureStatusChannel(manager);
        desiredRunning = getSharedPreferences(STATE_PREFS, MODE_PRIVATE)
                .getBoolean(PREF_DESIRED_RUNNING, false);
        recoveryBudget.restore(getSharedPreferences(STATE_PREFS, MODE_PRIVATE)
                .getInt(PREF_FAILED_CYCLES, 0));
        terminalFailure = getSharedPreferences(STATE_PREFS, MODE_PRIVATE)
                .getBoolean(PREF_TERMINAL_FAILURE, false);
        connectivityManager = (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
        Log.i(TAG, "VPN LIFECYCLE onCreate desired=" + desiredRunning
                + " always_on=" + isAlwaysOn()
                + " lockdown=" + isLockdownEnabled());
        wakeReceiver = new BroadcastReceiver() {
            @Override public void onReceive(Context context, Intent intent) {
                if (Intent.ACTION_SCREEN_OFF.equals(intent.getAction())) {
                    MBoxEventLog.event(context, "SCREEN_OFF");
                    return;
                }
                if (Intent.ACTION_SCREEN_ON.equals(intent.getAction())) MBoxEventLog.event(context, "SCREEN_ON");
                if (!desiredRunning) return;
                if (PowerManager.ACTION_DEVICE_IDLE_MODE_CHANGED.equals(intent.getAction())) {
                    PowerManager power = (PowerManager) getSystemService(POWER_SERVICE);
                    if (power == null) return;
                    MBoxEventLog.event(context, power.isDeviceIdleMode() ? "ANDROID_DOZE_ENTER" : "ANDROID_DOZE_EXIT");
                    if (power.isDeviceIdleMode()) return;
                }
                sleepRecoverySignals.incrementAndGet();
                synchronized (sleepRecoveryGate) { sleepRecoveryGate.notifyAll(); }
                if (state == State.RECOVERING || state == State.DISCONNECTED)
                    MBoxEventLog.event(MBoxVpnService.this, "RECOVERY_WAKE_SIGNAL");
                if (state != State.CONNECTED && !(state == State.RECOVERING && mbd3Carriers != null)) return;
                Process process = mbox;
                int pid = corePid;
                Mbd3Carriers carriers = mbd3Carriers;
                if (process == null || !process.isAlive() || pid <= 0 || carriers == null || process != mbox) return;
                long now = SystemClock.elapsedRealtime();
                long previous = lastWakeProbeElapsed.get();
                if (previous != 0 && now - previous < 10_000L) return;
                if (!lastWakeProbeElapsed.compareAndSet(previous, now)) return;
                boolean fast = carriers.recovery.wake(now, SystemClock.uptimeMillis(),
                        state == State.CONNECTED && "QUIC".equals(activeTransport), e -> MBoxEventLog.event(context, e));
                try {
                    android.os.Process.sendSignal(pid, fast ? OsConstants.SIGWINCH : OsConstants.SIGUSR1);
                    Log.i(TAG, "WAKE_PROBE requested");
                } catch (RuntimeException failure) { Log.w(TAG, "Wake probe request failed"); }
            }
        };
        IntentFilter wakeFilter = new IntentFilter();
        wakeFilter.addAction(Intent.ACTION_SCREEN_ON);
        wakeFilter.addAction(Intent.ACTION_SCREEN_OFF);
        wakeFilter.addAction(android.os.PowerManager.ACTION_DEVICE_IDLE_MODE_CHANGED);
        registerReceiver(wakeReceiver, wakeFilter);
        networkMonitor = new UnderlyingNetworkMonitor(connectivityManager, (previous, current, suspended) -> {
            if (!desiredRunning) return;
            if (previous != null && previous.equals(current)) {
                MBoxEventLog.event(this, suspended ? "NETWORK_SUSPENDED" : "NETWORK_RESUMED");
                if (terminalFailure || stopping.get() || switching.get()) return;
                if (suspended) {
                    markLabUnavailable();
                    updateState(State.RECOVERING, "");
                    updatePhase("Physical network lost; waiting for reconnection…");
                } else {
                    sleepRecoverySignals.incrementAndGet();
                    synchronized (sleepRecoveryGate) { sleepRecoveryGate.notifyAll(); }
                    Process process = mbox;
                    int pid = corePid;
                    if (pid > 0 && process != null && process.isAlive() && process == mbox && process != retiringCore) {
                        try { android.os.Process.sendSignal(pid, OsConstants.SIGUSR1); }
                        catch (RuntimeException ignored) { Log.w(TAG, "Network resume probe unavailable"); }
                    }
                }
                return;
            }
            if (previous != null) MBoxEventLog.event(this, "ANDROID_LOST_" + physical);
            physical = JournalSnapshot.kind(connectivityManager, current);
            if (current != null) MBoxEventLog.event(this, "ANDROID_AVAILABLE_" + physical);
            underlyingChangeGeneration.incrementAndGet();
            synchronized (sleepRecoveryGate) { sleepRecoveryGate.notifyAll(); }
            markLabUnavailable();
            MBoxEventLog.event(this, current == null ? "NETWORK_LOST" : "NETWORK_CHANGED");
            maintenanceAdvice.observe(this, connectivityManager, current, false);
            if (terminalFailure) return;
            quotaRetry.networkChanged();
            updateState(State.RECOVERING, "");
            updatePhase(current == null ? "Physical network lost; waiting for reconnection…"
                    : "Physical network changed; renewing MBox session…");
            Log.i(TAG, "NET stage=NETWORK code="
                    + (current == null ? "UNDERLYING_LOST" : "UNDERLYING_CHANGED"));
            // The supervisor handles loss and handover off the main looper.
        });
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent == null ? null : intent.getAction();
        // Only log the action category, never intent data or extras.
        String actionKind = ACTION_START.equals(action) ? "start"
                : ACTION_STOP.equals(action) ? "stop" : "system_or_null";
        Log.i(TAG, "VPN LIFECYCLE onStartCommand kind=" + actionKind
                + " flags=" + flags + " desired=" + desiredRunning);
        if (ACTION_STOP.equals(action)) {
            MBoxEventLog.event(this, "USER_DISCONNECT");
            if (holdTun && isLockdownEnabled() && tun != null) return START_STICKY;
            holdTun = isLockdownEnabled();
            requestStop();
            return holdTun ? START_STICKY : START_NOT_STICKY;
        }
        if (ACTION_START.equals(action)) MBoxEventLog.event(this, "USER_CONNECT");
        else if (ACTION_RECONNECT.equals(action)) MBoxEventLog.event(this, "USER_RECONNECT");
        else if (action == null || SERVICE_INTERFACE.equals(action)) {
            MBoxEventLog.event(this, "ANDROID_VPN_RESTART");
            if (holdTun && isLockdownEnabled()) return START_STICKY;
        }
        if (ACTION_RECONNECT.equals(action) && holdTun) action = ACTION_START;
        if (ACTION_RECONNECT.equals(action)) {
            // Never start a stopped VPN or create a second supervisor from a stale notification.
            if (!desiredRunning || stopping.get()) return START_NOT_STICKY;
            if (!canReconnect()) return START_STICKY;
            if (state == State.CONNECTED || state == State.RECOVERING) {
                Process process = mbox;
                int pid = corePid;
                if (process != null && process.isAlive() && pid > 0) {
                    try {
                        android.os.Process.sendSignal(pid, OsConstants.SIGUSR2);
                        recordCarrierLoss(true);
                        // The live core owns recovery, including while RECOVERING.
                        return START_STICKY;
                    }
                    catch (RuntimeException ignored) { Log.w(TAG, "Manual carrier recovery unavailable"); }
                }
            }
            recordCarrierLoss(true);
            action = ACTION_START;
        }
        if (ACTION_SWITCH_DIRECT.equals(action) || ACTION_SWITCH_SUBSCRIPTION.equals(action)) {
            requestSwitch(action, intent);
            return START_STICKY;
        }
        if (ACTION_START.equals(action)) {
            if (stopping.get()) return START_NOT_STICKY;
            if (desiredRunning && (quotaRetry.limited() || SubscriptionStore.needsAccessCheck(this))) return START_STICKY;
            holdTun = false;
            labFailureSince = 0;
            labWarningSent = false;
            ((NotificationManager) getSystemService(NOTIFICATION_SERVICE))
                    .cancel(LAB_RECOVERY_NOTIFICATION_ID);
            recoveryBudget.manualRetry();
            quotaRetry.reset();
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
        stoppedLogged.set(false);
        synchronized (this) {
            if (supervisor == null || !supervisor.isAlive()) {
                selectedPolicy = TransportSettings.mode(this);
                if (selectedPolicy == null) selectedPolicy = AppRuntime.udpLabEnabled(this)
                        ? QuicLabTransport.mode(this) : TransportPolicy.Mode.AUTO;
                TrafficStore.start(this);
                ensureForeground("Connecting…");
                supervisor = new Thread(this::runSupervisor, "MBox-supervisor");
                supervisor.start();
            }
        }
    }

    private void runSupervisor() {
        long reconnectDelay = RECONNECT_MIN_MS;
        boolean hasConnected = false;

        try {
            ConnectionSteps.reset();
            // Fail-closed: install the full-route TUN before any outer connection.
            updateState(State.CONNECTING, "");
            updatePhase("Preparing protected VPN interface and HEV…");
            ensureFailClosedVpnInterface();

            while (desiredRunning) {
                maybeNotifyLabRecoveryDelayed();
                String refusal = quotaRetry.reason(this);
                if (terminalFailure || refusal != null) {
                    if (refusal != null) ConnectionSteps.record(quotaRetry.limited() || SubscriptionStore.accountBlocked(this)
                            ? "ACCOUNT_LIMIT" : "RETRY_PAUSED", SystemClock.elapsedRealtime());
                    terminalFailure = true;
                    if (refusal != null) MBoxEventLog.event(this, "SUB_RETRY_PAUSED");
                    updateState(State.FAILED, refusal == null ? "VPN recovery requires manual retry" : refusal);
                    updatePhase(refusal == null ? "Auto recovery stopped; manual retry required" : refusal);
                    synchronized (recoveryGate) {
                        while (terminalFailure && desiredRunning) recoveryGate.wait();
                    }
                    if (!desiredRunning) break;
                    reconnectDelay = RECONNECT_MIN_MS;
                    continue;
                }
                if (!awaitUnderlyingNetworkIfNeeded()) break;
                ensureFailClosedVpnInterface();
                long attemptNetworkGeneration = underlyingChangeGeneration.get();
                long attemptSleepSignal = sleepRecoverySignals.get();
                updateState(hasConnected ? State.RECOVERING : State.CONNECTING, "");
                updatePhase(hasConnected ? "Recovering authenticated MBox session…" : "Preparing protected carriers…");
                try {
                    if (underlyingChangeGeneration.get() != attemptNetworkGeneration) throw new Exception("Underlying network changed");
                    connectionAttempts.incrementAndGet();
                    if (hasConnected) recoveryAttempts.incrementAndGet();
                    openingGeneration = attemptNetworkGeneration;
                    Process process = startCoreTransport();
                    if (underlyingChangeGeneration.get() != attemptNetworkGeneration) throw new Exception("Underlying network changed");
                    synchronized (quotaRetry) {
                        if (!desiredRunning || stopping.get()) break;
                        if (process != mbox || process == retiringCore || switching.get()) throw new Exception("Core replaced");
                        if (quotaRetry.limited()) throw new Exception("Account restricted");
                        markConnected();
                        MBoxEventLog.event(this, "SESSION_VERIFIED_" + activeTransport);
                    }
                    hasConnected = true;
                    long connectedAt = SystemClock.elapsedRealtime();
                    clearRecoveryFailuresAfterVerified();
                    // Also check on Always-on restores without a visible Activity.
                    ReleaseUpdates.maybeCheck(this);
                    Log.i(TAG, "VPN CONNECTED");

                    long observedNetworkGeneration = attemptNetworkGeneration;
                    while (desiredRunning && process.isAlive()) {
                        if (quotaRetry.limited() || (state == State.RECOVERING && quotaRetry.reason(this) != null)) break;
                        long since = mbd3RecoverySince;
                        if (Mbd3Recovery.expired(since, SystemClock.elapsedRealtime()) && mbd3RecoverySince == since && state == State.RECOVERING) {
                            MBoxEventLog.event(this, "MBD3_RECOVERY_ELAPSED_LIMIT");
                            updateState(State.RECOVERING, "");
                            process.destroy();
                            break;
                        }
                        long generation = underlyingChangeGeneration.get();
                        Network network = networkMonitor == null ? connectivityManager.getActiveNetwork() : networkMonitor.currentNetwork();
                        Mbd3Carriers carriers = mbd3Carriers;
                        if (carriers == null) break;
                        if (network == null && networkMonitor != null && networkMonitor.currentSuspended()) {
                            if (process.waitFor(3, TimeUnit.SECONDS)) break;
                            continue;
                        }
                        if (network == null) { carriers.close(); process.destroy(); break; }
                        boolean oldMaintenance = carriers.activeMaintenance();
                        boolean changed = carriers.refresh(network, !isScreenAsleep());
                        if (desiredRunning && !stopping.get() && !switching.get())
                            maintenanceAdvice.observe(this, connectivityManager, network, !changed && state == State.CONNECTED);
                        if (changed) {
                            updateState(State.RECOVERING, "");
                            updatePhase("Refreshing protected carrier gateways…");
                        }
                        // A short loss can end on the same network before refresh sees it.
                        if (generation != observedNetworkGeneration || changed || oldMaintenance != carriers.activeMaintenance()) {
                            observedNetworkGeneration = generation;
                            int pid = corePid;
                            if (pid > 0) try { android.os.Process.sendSignal(pid, OsConstants.SIGUSR1); }
                            catch (RuntimeException ignored) { }
                        }
                        if (!TProxyService.TProxyIsRunning() || bridge == null || !bridge.alive()) throw new Exception("HEV tun2socks terminated");
                        if (process.waitFor(3, TimeUnit.SECONDS)) break;
                    }
                    if (!desiredRunning) break;
                    if (quotaRetry.limited()) { cleanupCoreTransport(); continue; }
                    int code = process.isAlive() ? -1 : process.exitValue();
                    long connectedFor = SystemClock.elapsedRealtime() - connectedAt;
                    if (connectedFor >= STABLE_CONNECTION_MS) reconnectDelay = RECONNECT_MIN_MS;
                    if (!desiredRunning || process != mbox) break;

                    boolean expectedNetworkRestart = underlyingChangeGeneration.get() != attemptNetworkGeneration;
                    if (!expectedNetworkRestart && state == State.CONNECTED) recordCarrierLoss(false);
                    if (!expectedNetworkRestart) Log.e(TAG, "MBox core exited unexpectedly: " + code);
                    CoreDiagnostics.resetRtt();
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
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    break;
                } catch (Throwable error) {
                    if (!desiredRunning) break;
                    if (quotaRetry.limited()) { cleanupCoreTransport(); continue; }
                    if (underlyingChangeGeneration.get() != attemptNetworkGeneration) {
                        MBoxEventLog.event(this, "STARTUP_NETWORK_CHANGED");
                        cleanupCoreTransport();
                        reconnectDelay = RECONNECT_MIN_MS;
                        continue;
                    }
                    String message = error.getMessage() == null ? error.toString() : error.getMessage();
                    Log.w(TAG, "VPN transport attempt failed: " + MBoxLogSanitizer.sanitize(message));
                    markLabUnavailable();
                    if (!switching.get() && networkMonitor != null && networkMonitor.currentNetwork() != null) quotaRetry.startFailed(mbox != null);
                    MBoxEventLog.event(this, "RECOVERY_ATTEMPT_FAILED");
                    updateState(State.RECOVERING, MBoxLogSanitizer.sanitize(message));
                    updatePhase("Connection failed; replacing transport session…");
                    cleanupCoreTransport();
                }

                if (!desiredRunning) break;
                maybeNotifyLabRecoveryDelayed();

                boolean underlyingChanged = underlyingChangeGeneration.get() != attemptNetworkGeneration;
                if (!underlyingChanged && networkMonitor != null && networkMonitor.currentNetwork() == null) {
                    underlyingChanged = true;
                }
                if (underlyingChanged) {
                    reconnectDelay = RECONNECT_MIN_MS;
                    if (!awaitUnderlyingNetworkIfNeeded()) {
                        break;
                    }
                    Log.i(TAG, "RECONNECT reason=underlying_network immediate=true");
                    continue;
                }

                if (terminalFailure || quotaRetry.reason(this) != null) continue;
                // Screen-off network restrictions defer retries until wake, network change or a coarse timer.
                if (isScreenAsleep()) {
                    if (StabilitySettings.active(this)) {
                        try {
                            awaitRetryDelay(jitteredReconnectDelay(reconnectDelay), attemptNetworkGeneration, attemptSleepSignal);
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                            break;
                        }
                        reconnectDelay = Math.min(reconnectDelay * 2, RECONNECT_MAX_MS);
                        continue;
                    }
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
                updatePhase("VPN failed closed: " + MBoxLogSanitizer.sanitize(CoreDiagnostics.safeMessage(fatal)));
            }
        } finally {
            cleanupCoreTransport();
            synchronized (this) {
                if (Thread.currentThread() == supervisor) {
                    supervisor = null;
                }
            }

            if (!desiredRunning && !stopping.get() && !holdTun) {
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

        physical = JournalSnapshot.kind(connectivityManager, network);
        MBoxEventLog.event(this, "ANDROID_AVAILABLE_" + physical);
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

    private long labFailureWindowMs() { return recoveryGraceMinutes(this) * 60_000L; }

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

    // Network change, manual retry, wake or stop can interrupt the backoff.
    private void awaitRetryDelay(long delay, long generation, long signal) throws InterruptedException {
        long deadline = SystemClock.uptimeMillis() + delay;
        retryUntil = deadline;
        try {
            synchronized (sleepRecoveryGate) {
                while (desiredRunning && !stopping.get() && !terminalFailure
                        && generation == underlyingChangeGeneration.get()
                        && signal == sleepRecoverySignals.get()) {
                    long left = deadline - SystemClock.uptimeMillis();
                    if (left <= 0) break;
                    sleepRecoveryGate.wait(left);
                }
            }
        } finally { retryUntil = 0; }
    }
    private static volatile long retryUntil;
    static long retrySeconds() { return Math.max(0, retryUntil - SystemClock.uptimeMillis() + 999) / 1000; }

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
            manager.createNotificationChannel(NotificationSettings.alertChannel(this, manager, NotificationSettings.RECOVERY_CHANNEL));
            manager.notify(LAB_RECOVERY_NOTIFICATION_ID, new Notification.Builder(this, NotificationSettings.RECOVERY_CHANNEL)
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
        if (desiredRunning && !stopping.get() && !switching.get() && !terminalFailure && state != State.CONNECTED)
            maintenanceAdvice.sampleRecovery(this, connectivityManager, networkMonitor);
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
        updatePhase("Switching MBox profile…");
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
                recoveryBudget.manualRetry();
                quotaRetry.reset();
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
                updatePhase("MBox: profile switch failed; traffic blocked");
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
        retiringCore = process; // Its log pipe may drain after the new profile is active.
        if (process != null) CoreShutdown.request(process, corePid);
    }

    private Notification buildVpnNotification(String text) {
        return VpnNotification.build(this, CHANNEL_ID, text, notificationOpenIntent(), notificationStopIntent(), notificationReconnectIntent());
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
        ConnectionSteps.record(next, SystemClock.elapsedRealtime());
        if (desiredRunning) notifications.submit(state == State.CONNECTED);
        Log.i(TAG, "VPN PHASE " + safe);
    }

    private PendingIntent notificationStopIntent() {
        Intent stop = new Intent(this, MBoxVpnService.class).setAction(ACTION_STOP);
        return PendingIntent.getService(this, 73, stop,
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private boolean canReconnect() {
        return !switching.get() && !quotaRetry.limited() && (holdTun || ProfileActions.canReconnect(state));
    }

    private PendingIntent notificationReconnectIntent() {
        if (!canReconnect()) return null;
        Intent reconnect = new Intent(this, MBoxVpnService.class).setAction(ACTION_RECONNECT);
        return PendingIntent.getService(this, 74, reconnect,
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private PendingIntent notificationOpenIntent() {
        Intent openApp = new Intent(this, MainActivity.class)
                .setAction(ACTION_OPEN_STATUS)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP
                        | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        return PendingIntent.getActivity(this, 0, openApp,
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private String notificationText() {
        if (!desiredRunning || stopping.get() || instance != this) return null;
        if (state == State.CONNECTED) return "Connected via " + activeTransport + ": " + ProfileStore.profileName(this);
        return connectionPhase;
    }

    private void publishNotification(String text) {
        // Do not publish a queued status that is no longer current.
        if (!text.equals(notificationText())) return;
        ((NotificationManager) getSystemService(NOTIFICATION_SERVICE))
                .notify(NOTIFICATION_ID, buildVpnNotification(text));
    }

    private boolean notificationDisplayed(String text) {
        if (!text.equals(notificationText()) || state != State.CONNECTED) return true;
        return VpnNotification.displayed(this, NOTIFICATION_ID, text);
    }
    private void markConnected() {
        if (!quotaRetry.connected()) return;
        boolean newlyConnected = state != State.CONNECTED;
        if (newlyConnected) {
            lastSuccessfulConnectionElapsed = SystemClock.elapsedRealtime();
            labFailureSince = 0;
            labWarningSent = false;
            ((NotificationManager) getSystemService(NOTIFICATION_SERVICE)).cancel(LAB_RECOVERY_NOTIFICATION_ID);
        }
        updateState(State.CONNECTED, "");
        updatePhase("Encrypted remote session verified via " + activeTransport);
        if (newlyConnected && desiredRunning && !stopping.get() && !switching.get())
            maintenanceAdvice.sampleConnected(this, connectivityManager, networkMonitor);
    }

    private void updateState(State newState, String error) {
        State previous = state;
        lastError = MBoxLogSanitizer.sanitize(error);
        if (!lastError.isEmpty()) {
            lastFailure = JournalSnapshot.errorCode(lastError);
            MBoxEventLog.event(this, "APP_FAILURE_" + lastFailure);
        }
        state = newState;
        if (newState != State.CONNECTED) TrafficBridge.route("", "OTHER");
        if (previous != newState) {
            MBoxEventLog.event(this, "VPN_STATE_" + newState.name());
            if (desiredRunning) notifications.submit(newState == State.CONNECTED);
            MBoxTileService.requestRefresh(this);
        }
    }

    private synchronized Process startCoreTransport() throws Exception {
        cleanupCoreTransport();
        long attemptDeadline = SystemClock.elapsedRealtime() + 30_000L;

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
        if (selectedPolicy == TransportPolicy.Mode.QUIC && !QuicLabTransport.configured(this)) {
            throw new SecurityException("QUIC is not configured in the imported profile");
        }
        String httpStack = ProfileStore.androidHttpStack(this);
        if (selectedPolicy != TransportPolicy.Mode.QUIC && !"cronet".equals(httpStack)) {
            throw new SecurityException("Android VPN requires Cronet fail-closed transport; Go HTTP is diagnostic-only");
        }
        List<String> endpointAddresses = new ArrayList<>();
        if (networkDebug) {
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
        updatePhase("Preparing protected carrier gateways…");
        CoreDiagnostics.resetRtt();
        plannedCarrierChange = false;
        mbd3Carriers = new Mbd3Carriers(this, endpointUrl, networkDebug, selectedPolicy, TransportSettings.mbd3Failback(this));
        physical = JournalSnapshot.kind(connectivityManager, underlyingNetwork);
        mbd3Carriers.refresh(underlyingNetwork, !isScreenAsleep());
        if (SystemClock.elapsedRealtime() >= attemptDeadline)
            throw new Exception("Local transport exceeded 30-second attempt");
        updatePhase("Local transport ready; preparing encrypted MBox session…");

        CountDownLatch coreReady = new CountDownLatch(1);
        CountDownLatch remoteVerified = new CountDownLatch(1);
        // Persisted PSK stays Keystore-encrypted; plaintext exists only until
        // the core loads it. try-with-resources covers every failure path.
        try (ProfileStore.RuntimeMaterialization runtimeProfile = ProfileStore.materializeRuntimeConfig(this)) {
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
            processBuilder.environment().put("MBOX_UDP_MODE", TransportSettings.udpMode(this).name().toLowerCase(java.util.Locale.ROOT));
            processBuilder.environment().put("MBOX_HEV_UNIX", AppRuntime.socksSocket(this));
            processBuilder.environment().put("MBOX_DEVICE_ID", ProfileStore.installationDeviceId(this));
            processBuilder.environment().put("MBOX_MBD3_CARRIERS", mbd3Carriers.path());
            if (TransportSettings.datagramsEnabled(this)) processBuilder.environment().put("MBOX_DATAGRAM", "1");
            updatePhase("Starting MBox core and remote authentication…");
            if (SystemClock.elapsedRealtime() >= attemptDeadline)
                throw new Exception("MBox core startup exceeded 30-second attempt");
            Process process = processBuilder.start();
            lastWakeProbeElapsed.set(0);
            mbox = process;
            activeProtocol = "MBD3";
            MBoxEventLog.event(this, "CORE_STARTED_MBD3");
            CoreDiagnostics diagnostics = new CoreDiagnostics();
            coreDiagnostics = diagnostics;
            String owner = SubscriptionStore.activeId(this);
            logReader = new Thread(() -> readCoreLog(process, coreReady, remoteVerified, diagnostics, owner), "MBox-log");
            logReader.start();
            waitForCore(process, coreReady, attemptDeadline);
            updateState(State.VERIFYING, "");
            updatePhase("Checking authenticated remote response…");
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

    private void readCoreLog(Process process, CountDownLatch ready, CountDownLatch verified, CoreDiagnostics diagnostics, String owner) {
        String verifiedMbd3Path = null;
        long verifiedMbd3Generation = 0;
        java.util.function.Consumer<String> onEvent = event -> {
            MBoxEventLog.event(this, event);
            synchronized (quotaRetry) {
                if (process != mbox || process == retiringCore || !desiredRunning || switching.get()) return;
                if (event.startsWith("CORE_FATAL_")) CoreDiagnostics.lastFatal = event;
                if (state != State.CONNECTED || "MBD3_ACCOUNT_LIMIT".equals(event)) quotaRetry.observe(this, owner, event);
                ConnectionSteps.transport(event, state, SystemClock.elapsedRealtime());
            }
        };
        Mbd3EventDiagnostics mbd3Events = new Mbd3EventDiagnostics(onEvent);
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(process.getInputStream()))) {
            String line;
            while ((line = reader.readLine()) != null) {
                // Keep per-process diagnostics even if the core exits before its pipe drains.
                mbd3Events.accept(line, SystemClock.elapsedRealtime());
                if (process == retiringCore) continue;
                String fatalEvent = CoreExitReason.eventLabel(line);
                if (fatalEvent != null) { onEvent.accept(fatalEvent); continue; }
                String buildEvent = diagnostics.acceptBuild(line);
                if (buildEvent != null) { MBoxEventLog.event(this, buildEvent); continue; }
                if (diagnostics.acceptStats(line, SystemClock.elapsedRealtime())) continue;
                String httpEvent = CoreDiagnostics.httpFailure(line);
                if (httpEvent != null) { onEvent.accept(httpEvent); continue; }
                int reported = CoreDiagnostics.parseCorePid(line);
                if (reported > 0) {
                    synchronized (quotaRetry) { if (process == mbox) corePid = reported; }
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
                    CoreDiagnostics.acceptPathRtt(line);
                    if (line.contains("NET stage=MBD3 code=FAILBACK_PROBE_OK")) {
                        MBoxEventLog.event(this, "MBD3_FAILBACK_PROBE_OK");
                    } else if (line.contains("NET stage=MBD3 code=FAILBACK_PROBE_FAILED")) {
                        MBoxEventLog.event(this, "MBD3_FAILBACK_PROBE_FAILED");
                    }
                    if (line.contains("NET stage=MBD3 code=MANUAL_RECONNECT") || line.contains("NET stage=MBD3 code=PLANNED_SWITCH")) {
                        plannedCarrierChange = true;
                    } else if (line.contains("NET stage=MBD3 code=PASSIVE_WAIT")) {
                        mbd3RecoverySince = 0;
                        updatePhase("Waiting for traffic or wake…");
                    } else if (line.contains("NET stage=MBD3 code=PASSIVE_RESUME")) {
                        mbd3RecoverySince = SystemClock.elapsedRealtime();
                    } else if (line.contains("NET stage=MBD3 code=CARRIER_LOST")) {
                        if (!plannedCarrierChange && state == State.CONNECTED) recordCarrierLoss(false);
                        plannedCarrierChange = false;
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
                        // HEALTH restarts the core without setting the profile-switch lock.
                    }
                }
                if (CoreDiagnostics.healthVerified(line)) {
                    Mbd3Carriers carriers = mbd3Carriers;
                    if (process != mbox || !desiredRunning || carriers == null) continue;
                    {
                        Network current = networkMonitor == null ? connectivityManager.getActiveNetwork() : networkMonitor.currentNetwork();
                        boolean valid = verifiedMbd3Path != null && carriers.verified(verifiedMbd3Path, verifiedMbd3Generation, current)
                                && process != retiringCore && process == mbox && !quotaRetry.limited();
                        if (!valid || terminalFailure || stopping.get() || switching.get()) continue;
                        carriers.recovery.verified(SystemClock.elapsedRealtime(), SystemClock.uptimeMillis(), e -> MBoxEventLog.event(this, e));
                        mbd3RecoverySince = 0;
                        mbd3Events.verified(verifiedMbd3Path, verifiedMbd3Generation);
                        activeTransport = verifiedMbd3Path;
                        TrafficBridge.route(activeTransport, JournalSnapshot.kind(connectivityManager, current));
                        verifiedMbd3Path = null;
                        if (verified.getCount() == 0) markConnected();
                    }
                    // The supervisor publishes the first CONNECTED state.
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
        awaitStartup(process, ready, deadline, "MBox core exited before session startup", "MBox core not ready within 30-second attempt");
    }
    private void waitForRemoteVerification(Process process, CountDownLatch verified, long deadline) throws Exception {
        awaitStartup(process, verified, deadline, "MBox core exited before remote verification", "Remote MBox session not verified within 30-second attempt");
    }
    private void awaitStartup(Process process, CountDownLatch ready, long deadline, String exited, String timeout) throws Exception {
        while (SystemClock.elapsedRealtime() < deadline) {
            maybeNotifyLabRecoveryDelayed();
            if (!desiredRunning) throw new InterruptedException("VPN stopped");
            if (openingGeneration != underlyingChangeGeneration.get()) throw new Exception("Underlying network changed");
            if (ready.await(Math.min(200, Math.max(1, deadline - SystemClock.elapsedRealtime())), TimeUnit.MILLISECONDS)) return;
            if (!process.isAlive()) {
                logReader.join(500); // Drain final account/config events before the retry decision.
                throw new Exception(exited);
            }
        }
        throw new Exception(timeout);
    }

    private void requestStop() {
        if (!stopping.compareAndSet(false, true)) return;
        desiredRunning = false;
        maintenanceAdvice.reset(this);
        synchronized (sleepRecoveryGate) { sleepRecoveryGate.notifyAll(); }
        updateState(State.STOPPING, "");
        MBoxEventLog.event(this, "VPN_STOP_REQUESTED");
        // Never wait for child processes, Cronet or HEV on Android's main thread.
        new Thread(() -> {
            try {
                setDesiredRunning(false);
                Thread thread = supervisor;
                if (thread != null) thread.interrupt();
                if (thread != null && thread != Thread.currentThread()) thread.join();
                cleanupCoreTransport();
                TrafficStore.finish();
                if (holdTun && !released && tun == null) {
                    try { ensureFailClosedVpnInterface(); }
                    catch (Exception denied) { MBoxEventLog.event(this, "VPN_BLOCKING_TUN_UNAVAILABLE"); }
                }
                if (holdTun && !released && tun != null) {
                    activeTransport = connectionPhase = "";
                    MBoxEventLog.event(this, "VPN_LOCKDOWN_PAUSED");
                    android.os.Handler main = new android.os.Handler(getMainLooper());
                    main.post(() -> {
                        if (released || !holdTun) { new Thread(this::cleanupAllTransport).start(); return; }
                        ensureForeground(UiLanguage.text(this, "Paused · Lockdown blocks traffic", "Пауза · Lockdown блокирует трафик"));
                        stopping.set(false);
                        updateState(State.STOPPED, "");
                    });
                    return;
                }
                cleanupAllTransport();
                updateState(State.STOPPED, "");
                MBoxEventLog.event(this, "VPN_STOPPED");
                logStoppedOnce();
                stopForeground(STOP_FOREGROUND_REMOVE);
                stopSelf();
            } catch (Throwable failure) {
                Log.e(TAG, "VPN shutdown failed code=" + failure.getClass().getName());
                MBoxEventLog.event(this, "VPN_STOP_ERROR");
                updateState(State.FAILED, "VPN shutdown failed");
            }
        }, "MBox-async-stop").start();
    }

    private synchronized void ensureFailClosedVpnInterface() throws Exception {
        if (tun != null && bridge != null && bridge.alive() && TProxyService.TProxyIsRunning()) {
            return;
        }
        if (tun == null) {
            tun = AppRuntime.establish(new Builder());
            if (tun == null) {
                throw new Exception("Android не создал fail-closed VPN TUN");
            }
            MBoxEventLog.event(this, "VPN_TUN_ESTABLISHED");
        }

        bridge = TrafficBridge.start(this, tun, bridge);
        Log.i(TAG, "VPN MODE always_on=" + isAlwaysOn() + " lockdown=" + isLockdownEnabled());
        Log.i(TAG, "VPN FAIL_CLOSED_TUN_READY");
    }

    private synchronized void cleanupCoreTransport() {
        datagramState = "off";
        cleaning = true;
        try {
            int pid;
            Process process = mbox;
            synchronized (quotaRetry) {
                pid = corePid;
                corePid = 0;
                mbox = null;
            }
            mbd3RecoverySince = 0;
            activeProtocol = "";
            retiringCore = null;
            if (process != null && process.isAlive()) {
                MBoxEventLog.event(this, "CORE_STOP_REQUESTED");
                if (!CoreShutdown.finish(process, pid)) MBoxEventLog.event(this, "CORE_STOP_FORCED");
            }

            Mbd3Carriers carriers = mbd3Carriers;
            mbd3Carriers = null;
            if (carriers != null) carriers.close();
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
            // Security invariant: class name only; third-party HEV messages are unbounded.
            Log.w(TAG, "HEV stop failed code=" + error.getClass().getName());
        }
        try {
            if (bridge != null) { bridge.close(); bridge = null; }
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
        released = true;
        holdTun = false;
        MBoxEventLog.event(this, "APP_SERVICE_DESTROYED");
        Log.i(TAG, "VPN LIFECYCLE onDestroy");
        desiredRunning = false;
        Thread thread = supervisor;
        if (thread != null) thread.interrupt();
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
        if (instance == this) instance = null;
        super.onDestroy();
    }

    @Override
    public void onRevoke() {
        released = true;
        holdTun = false;
        MBoxEventLog.event(this, "ANDROID_VPN_REVOKED");
        requestStop();
        super.onRevoke();
    }
}
