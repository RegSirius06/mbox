"""Run the actual shutdown helper against a child that needs time to send CLOSE."""
from pathlib import Path
import subprocess

JAVA = Path(__file__).resolve().parents[1] / "android/app/src/main/java/io/mbox/android"


def test_interrupted_shutdown(tmp_path):
    (tmp_path / "OsConstants.java").write_text("package android.system; public class OsConstants {public static final int SIGTERM=15;}")
    (tmp_path / "ErrnoException.java").write_text("package android.system; public class ErrnoException extends Exception {}")
    (tmp_path / "Os.java").write_text("""package android.system;
public class Os {
    public static void kill(int pid, int sig) throws ErrnoException {
        assert sig == OsConstants.SIGTERM;
        if (!ProcessHandle.of(pid).orElseThrow().destroy()) throw new ErrnoException();
    }
}""")
    (tmp_path / "Replay.java").write_text("""package io.mbox.android;
import java.util.concurrent.TimeUnit;
class Replay {
    static Process start(String action) throws Exception {
        Process p = new ProcessBuilder("sh", "-c", "trap '" + action + "' TERM; echo READY; while true; do sleep .05; done").start();
        assert "READY".equals(p.inputReader().readLine());
        return p;
    }
    public static void main(String[] args) throws Exception {
        Process p = start("sleep .15; exit 42");
        Thread.currentThread().interrupt();
        assert CoreShutdown.finish(p, (int)p.pid());
        assert Thread.interrupted();
        assert p.exitValue() == 42;
        Process hung = start("");
        long begin = System.nanoTime();
        assert !CoreShutdown.finish(hung, (int)hung.pid());
        assert hung.waitFor(2, TimeUnit.SECONDS);
        assert System.nanoTime()-begin >= 1_900_000_000L;
        assert !Thread.interrupted();
    }
}""")
    subprocess.run(["javac", "--release", "17", "-d", str(tmp_path), *map(str, tmp_path.glob("*.java")),
                    str(JAVA / "CoreShutdown.java")], check=True)
    subprocess.run(["java", "-ea", "-cp", str(tmp_path), "io.mbox.android.Replay"], check=True, timeout=15)
    service = (JAVA / "MBoxVpnService.java").read_text().split("private synchronized void cleanupCoreTransport()", 1)[1]
    assert service.index("CoreShutdown.finish(process, pid)") < service.index("carriers.close()")
