#!/usr/bin/env python3
"""Upgrade a running systemd Origin and its existing production QUIC gateway."""
import argparse
import fcntl
import hashlib
import hmac
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import sqlite3
import stat
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
GATEWAYS = ("mbox-quic.service", "mbox-native-quic.service")
BIN = Path("/usr/local/bin/mbox-native-quic")
ORIGIN = "mbox-server.service"
ADMIN = "mbox-admin.service"
SUB = "mbox-subscription.service"
COUNTERS = ("active_sessions", "probe_accepted", "open_accepted", "open_busy", "open_canceled",
            "open_policy_denied", "open_route_denied", "resume_denied", "auth_failures",
            "handshake_rate_limited", "origin_auth_failures", "origin_admission_rejects",
            "session_admission_rejects", "http_5xx", "open_buffer_rejects", "open_pending_rejects",
            "open_carrier_rejects", "logical_origins", "detached_origins", "queued_bytes",
            "down_budget_waits", "origin_nonce_capacity_rejects", "reduced_buffer_opens",
            "queue_budget_rejects", "aptcp_reserved_bytes", "queue_limit_bytes", "replay_bytes", "origin_replay_entries")


def run(*args):
    subprocess.run(args, check=True, cwd=ROOT, stdin=subprocess.DEVNULL)


def output(*args):
    return subprocess.check_output(args, text=True, cwd=ROOT).strip()


def active(unit):
    return subprocess.run(["systemctl", "is-active", "--quiet", unit]).returncode == 0


def gateway():
    loaded = [u for u in GATEWAYS if active(u)]
    if len(loaded) != 1:
        raise RuntimeError("Expected one active production gateway: " + ", ".join(GATEWAYS))
    return loaded[0]


def check_process(unit, binary):
    pid = int(output("systemctl", "show", "-p", "MainPID", "--value", unit))
    if pid < 2 or not active(unit) or not os.path.samefile(f"/proc/{pid}/exe", binary):
        raise RuntimeError(f"{unit}: running executable differs from {binary}")
    if unit in GATEWAYS and f"pid={pid}," not in output("ss", "-H", "-lunp"):
        raise RuntimeError(f"{unit}: no listening UDP socket for MainPID")
    return pid


def origin_get(transport, endpoint):
    # Plain HTTP is permitted only to the configured local numeric listener.
    host, port = transport["listen"].rsplit(":", 1)
    addr = ipaddress.ip_address(host.strip("[]"))
    if addr.is_unspecified:
        addr = ipaddress.ip_address("127.0.0.1" if addr.version == 4 else "::1")
    if not addr.is_loopback:
        raise RuntimeError("Origin check requires a local loopback listener")
    path = transport["base_path"] + endpoint
    keyfile = Path(transport["origin_hmac_secret_file"])
    if not keyfile.is_absolute() or not stat.S_ISREG(keyfile.lstat().st_mode):
        raise RuntimeError("Unexpected origin key path")
    secret = bytes.fromhex(keyfile.read_text().strip())
    if len(secret) != 32:
        raise RuntimeError("Unexpected origin key size")
    stamp, nonce = str(int(time.time())), secrets.token_hex(16)
    message = "\n".join(("GET", path, "", stamp, nonce, hashlib.sha256(b"").hexdigest()))
    headers = {"X-MBox-Origin-Timestamp": stamp, "X-MBox-Origin-Nonce": nonce,
               "X-MBox-Origin-Signature": hmac.new(secret, message.encode(), "sha256").hexdigest()}
    conn = http.client.HTTPConnection(str(addr), int(port), timeout=3)
    try:
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Local {endpoint}: HTTP {response.status}")
        return response.read(65536)
    finally:
        conn.close()


def origin_check(updated=False):
    check_process(ORIGIN, "/usr/local/bin/mbox-server")
    transport = json.loads(Path("/etc/mbox/server.json").read_text())["transport"]
    host, port = transport["upstream"].rsplit(":", 1)
    with socket.create_connection((host.strip("[]"), int(port)), timeout=3):
        pass
    if origin_get(transport, "/health/ready").strip() != b"ready":
        raise RuntimeError("Unexpected Origin readiness response")
    metrics = json.loads(origin_get(transport, "/metrics"))
    if updated and not all(type(metrics.get(k)) is int for k in COUNTERS):
        raise RuntimeError("New Origin counters unavailable")
    print("ORIGIN_READY", {k: metrics[k] for k in COUNTERS if type(metrics.get(k)) is int}, flush=True)


def verify_gateway(unit):
    last = None
    for _ in range(10):
        time.sleep(1)
        try:
            pid = check_process(unit, BIN)
            if pid == last:
                print("QUIC_UDP_READY", unit, pid, flush=True)
                return
            last = pid
        except (OSError, RuntimeError, subprocess.CalledProcessError):
            last = None
    raise RuntimeError("QUIC service did not stabilize")


def replace_binary(src):
    with tempfile.NamedTemporaryFile(dir=BIN.parent, prefix=".mbox-quic-", delete=False) as f:
        tmp = Path(f.name)
        try:
            with src.open("rb") as source:
                shutil.copyfileobj(source, f)
            f.flush()
            os.fchmod(f.fileno(), 0o755)
            os.fsync(f.fileno())
            f.close()
            os.replace(tmp, BIN)
        finally:
            tmp.unlink(missing_ok=True)


def restore_gateway(folder):
    folder = Path(folder)
    if not re.fullmatch(r"/root/mbox-quic-backup\.[a-zA-Z0-9_-]+", str(folder)):
        raise RuntimeError("Expected the QUIC_BACKUP directory printed during upgrade")
    binary = folder / BIN.name
    for path in (folder, binary, folder / "unit", folder / "sha256"):
        info = path.lstat()
        kind = stat.S_ISDIR if path == folder else stat.S_ISREG
        if not kind(info.st_mode) or info.st_uid or info.st_mode & 0o022:
            raise RuntimeError("Unsafe QUIC backup")
    unit = (folder / "unit").read_text().strip()
    if unit not in GATEWAYS or hashlib.sha256(binary.read_bytes()).hexdigest() != (folder / "sha256").read_text().strip():
        raise RuntimeError("QUIC backup failed verification")
    replace_binary(binary)
    run("systemctl", "restart", unit)
    verify_gateway(unit)


def apply_gateway(unit, candidate, backup):
    try:
        replace_binary(candidate)
        run("systemctl", "restart", unit)
        verify_gateway(unit)
        origin_check(updated=True)
    except BaseException:
        print("Gateway check failed. Restoring previous QUIC binary.", flush=True)
        restore_gateway(backup)
        raise


def upgrade(unit, subscriptions, admin):
    with tempfile.TemporaryDirectory(prefix="mbox-build-", dir="/var/tmp") as tmp:
        candidate = Path(tmp) / BIN.name
        subprocess.run(["go", "build", "-trimpath", "-ldflags=-s -w", "-o", candidate, "."],
                       check=True, cwd=ROOT / "native-quic")
        run("mboxctl", "backup", "create")
        backup = Path(tempfile.mkdtemp(prefix="mbox-quic-backup.", dir="/root"))
        check_process(unit, BIN)
        old = backup / BIN.name
        shutil.copyfile(BIN, old)
        (backup / "unit").write_text(unit)
        (backup / "sha256").write_text(hashlib.sha256(old.read_bytes()).hexdigest())
        print("QUIC_BACKUP=" + str(backup), flush=True)
        try:
            run("bash", "install.sh", "--upgrade-origin")
        finally:
            # Requires=mbox-server.service can stop an independently managed gateway.
            if active(ORIGIN) and not active(unit):
                run("systemctl", "start", unit)
        origin_check(updated=True)
        verify_gateway(unit)
        apply_gateway(unit, candidate, backup)
    if subscriptions:
        run("bash", "install.sh", "--with-subscriptions")
    elif admin:
        run("bash", "install.sh", "--with-admin")
    for service, expected in ((ADMIN, admin), (SUB, subscriptions)):
        if expected and not active(service):
            raise RuntimeError(service + " did not return to active state")
    verify_gateway(unit)
    origin_check(updated=True)
    print("MBOX_STACK_LOCAL_OK")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("check", "status", "apply"):
        modes.add_argument("--" + mode, action="store_true")
    modes.add_argument("--restore-quic", metavar="QUIC_BACKUP")
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise SystemExit("Run as root on the existing Origin")
    os.umask(0o077)
    os.environ["PATH"] = "/usr/local/go/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
    with open("/run/mbox-upgrade.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.restore_quic:
            return restore_gateway(args.restore_quic)
        unit = gateway()
        if not stat.S_ISREG(BIN.lstat().st_mode):
            raise RuntimeError("Expected a regular production gateway binary")
        check_process(unit, BIN)
        origin_check()
        subscriptions, admin = active(SUB), active(ADMIN)
        print(f"QUIC={unit} subscriptions={subscriptions} admin={admin}", flush=True)
        if args.status:
            return
        run("bash", "install.sh", "--check")
        run("mboxctl", "config", "validate")
        run("python3", "-B", "tools/mboxctl/mboxctl.py", "config", "validate")
        db = sqlite3.connect("file:/var/lib/mbox/users.db?mode=ro", uri=True, timeout=10)
        try:
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("SQLite integrity check failed")
        finally:
            db.close()
        if subscriptions:
            run("python3", "-B", "tools/mbox-subscription/mbox_subscription.py", "check")
        if args.apply:
            if not Path("/etc/mbox/mbox.conf").is_file():
                raise RuntimeError("Expected an existing managed Origin configuration")
            upgrade(unit, subscriptions, admin)
        else:
            print("MBOX_STACK_PREFLIGHT_OK")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Stopped: {error}") from None
