#!/usr/bin/env python3
"""MBox Android field diagnostics, Python 3.10+. No network requests or uploads.

Analyze an exported MBox journal offline, or sample one USB device while awake.
Only fixed labels, relative times, aggregate process data and APK digests leave
the parser. Never copy raw UI text, logcat, device IDs or profile information.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET


PACKAGE = "io.mbox.android"
RECORD = re.compile(
    r"\S+Z mono_ms=([0-9]{1,16}) seq=([0-9]{1,16}) source=(?:ANDROID|APP|USER|CORE)"
    r" event=([A-Z0-9_:-]{1,96})(?: dropped=([0-9]{1,12}))?")
WAKE = re.compile(r"MBD3_WAKE_AGE_MS_([0-9]{1,12})_SLEEP_MS_([0-9]{1,12})")
PROOF = re.compile(r"MBD3_WAKE_VERIFIED_MS_([0-9]{1,12})")
PATH = re.compile(r"MBD3_PATH_VERIFIED_(QUIC|HTTPS)_GEN_[0-9]{1,12}")
ALLOW = re.compile(
    r"SCREEN_(?:OFF|ON)|ANDROID_(?:DOZE_(?:ENTER|EXIT)|(?:LOST|AVAILABLE)_(?:MOBILE|WIFI|OTHER))"
    r"|NETWORK_(?:LOST|CHANGED)|MAINTENANCE_(?:ACTIVE|PASSIVE)|USER_(?:CONNECT|DISCONNECT|RECONNECT)"
    r"|VPN_(?:START|STOPPED|STOP_REQUESTED|TUN_(?:ESTABLISHED|CLOSED)|NOTIFICATION_CONNECTED_(?:RETRY|CONFIRMED)"
    r"|STATE_(?:STOPPED|STOPPING|SWITCHING|CONNECTING|DISCONNECTED|VERIFYING|RECOVERING|FAILED|CONNECTED))"
    r"|CORE_(?:STARTED_MBD3|STOP_REQUESTED|EXIT_(?:NETWORK_CHANGE|ERROR|UNEXPECTED_ZERO)"
    r"|HTTP_(?:OPEN|UP|DOWN)_(?:[1-5][0-9]{2}|TIMEOUT|IO))"
    r"|QUIC_(?:GATEWAY_(?:READY|LOG_END)|HANDSHAKE_(?:PRIMARY_OK|SECOND_SOCKET|SMALL_OK|FAILED))"
    r"|DATAGRAM_(?:ACTIVE|FALLBACK|UNAVAILABLE_STRICT)|SUB_(?:RETRY_PAUSED|DENIED_TRAFFIC_LIMIT)"
    r"|MBD3_(?:CARRIER_(?:LOST|RESUMED)|ACCOUNT_LIMIT|RECOVERY_(?:EXHAUSTED|ELAPSED_LIMIT|WAKE_RETRY"
    r"|PAUSE_SECONDS_(?:10|30|60|120))|FAILBACK_PROBE_(?:OK|FAILED)|PREFLIGHT_DEADLINE"
    r"|PREFLIGHT_HTTP_[1-5][0-9]{2}_(?:QUIC|HTTPS)|(?:PREFLIGHT|OPEN|RESUME)_(?:OK|FAILED)_(?:QUIC|HTTPS)"
    r"|(?:MANUAL|AUTO)_RECONNECT|PLANNED_SWITCH|SWITCH_(?:QUIC_TO_HTTPS|HTTPS_TO_QUIC))")


def analyze(text, all_sessions=False):
    rows = [m.groups() for line in text.splitlines() if (m := RECORD.fullmatch(line.strip()))]
    if not rows:
        raise ValueError("No MBox journal entries")
    # Exports can contain the previous day's log and a different APK build.
    start = 0 if all_sessions else max((i for i, row in enumerate(rows)
                                        if row[2] == "VPN_START"), default=0)
    report = {"scope": "all" if all_sessions else "latest VPN start or available fragment",
              "older_records_skipped": start, "records": len(rows) - start,
              "gaps": 0, "dropped": 0, "resets": 0, "wakes": [], "recoveries": [],
              "counts": Counter(), "timeline_ms": []}
    for key, pattern in (("Maintenance", "Active|Passive"), ("Running policy", "AUTO|QUIC|HTTPS|none"),
                         ("Physical", "MOBILE|WIFI|OTHER"), ("Verified transport", "QUIC|HTTPS|none"),
                         ("VPN notification posted", "true|false"), ("Lockdown", "true|false|unknown")):
        match = re.search(rf"^{key}=({pattern})(?: available=(?:true|false))?\r?$", text, re.M)
        if match:
            report.setdefault("snapshot", {})[key] = match[1]
    wake = loss = off = previous = last = path = None
    planned = False
    origin = int(rows[start][0])
    for stamp, seq, event, drops in rows[start:]:
        now, seq = int(stamp), int(seq)
        if previous is not None and (seq <= previous or now < last):
            report["resets"] += 1
            wake = loss = off = path = None
            planned = False
            origin = now
            report["timeline_ms"].append([0, "PROCESS_OR_CLOCK_RESET"])
        elif previous is not None and seq != previous + 1:
            report["gaps"] += seq - previous - 1
            wake = loss = off = path = None
            planned = False
        previous, last = seq, now
        report["dropped"] += int(drops or 0)
        at = now - origin
        age, proof, verified = WAKE.fullmatch(event), PROOF.fullmatch(event), PATH.fullmatch(event)
        if event.startswith("CORE_FATAL_"):
            event = "CORE_FATAL"
        elif verified:
            event = "PATH_VERIFIED_" + verified[1]
        elif age:
            event = "WAKE_PROBE"
        elif proof:
            event = "WAKE_VERIFIED"
        elif not ALLOW.fullmatch(event):
            continue
        report["counts"][event] += 1
        report["timeline_ms"].append([at, event])
        if event in {"VPN_START", "VPN_STOPPED", "VPN_STOP_REQUESTED", "CORE_STARTED_MBD3",
                     "CORE_STOP_REQUESTED", "CORE_FATAL", "USER_DISCONNECT"}:
            wake = loss = path = off = None
            planned = False
        if event == "SCREEN_OFF":
            off, wake = now, None
        if event == "SCREEN_ON" or age:
            # Doze exit can dispatch the probe before SCREEN_ON. The second
            # broadcast can be coalesced by the service within ten seconds.
            if (event == "SCREEN_ON" and wake is not None and "screen_off_ms" not in wake
                    and at - wake["at_ms"] < 10000):
                wake["screen_on_ms"] = at - wake["at_ms"]
            elif not age or wake is None or "probe_ms" in wake or at - wake["at_ms"] >= 10000:
                wake = {"at_ms": at, "path_before": path, "verified_ms": None}
                report["wakes"].append(wake)
            if event == "SCREEN_ON":
                wake["screen_off_ms"] = None if off is None else now - off
                off = None
            if age:
                wake.update(age_ms=int(age[1]), suspend_ms=int(age[2]), probe_ms=at - wake["at_ms"])
        if event == "MBD3_PLANNED_SWITCH":
            planned = True
        if event == "MBD3_CARRIER_LOST":
            loss = {"at_ms": at, "from": path, "planned": planned, "verified_ms": None}
            planned = False
            report["recoveries"].append(loss)
        if event == "MBD3_CARRIER_LOST" or event.startswith("MBD3_RESUME_OK_") or event == "MBD3_CARRIER_RESUMED":
            stage = {"MBD3_CARRIER_LOST": "loss_ms", "MBD3_CARRIER_RESUMED": "resumed_ms"}.get(event, "resume_ok_ms")
            for item in (wake, loss):
                if item is not None:
                    item.setdefault(stage, at - item["at_ms"])
        if proof and wake is not None and "probe_ms" in wake:
            wake.update(probe_to_verified_ms=int(proof[1]), verified_ms=at - wake["at_ms"],
                        proof="wake_heartbeat")
            wake = None
        if verified:
            path = verified[1]
            if wake is not None:
                wake.update(verified_ms=at - wake["at_ms"], proof="next_path_event")
                wake = None
            if loss is not None:
                loss.update(to=path, verified_ms=at - loss["at_ms"])
                loss = None
    durations = [w["probe_to_verified_ms"] for w in report["wakes"] if "probe_to_verified_ms" in w]
    report["wake_summary"] = {"probe_confirmed": len(durations),
                              "unconfirmed_probes": sum("probe_ms" in w for w in report["wakes"]) - len(durations),
                              "over_5s": sum(n > 5000 for n in durations), "max_ms": max(durations, default=None)}
    return report


def adb(*args):
    sdk = os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT")
    if not sdk:
        sdk = Path.home() / ("AppData/Local/Android/Sdk" if os.name == "nt" else "Android/Sdk")
    binary = shutil.which("adb") or str(Path(sdk) / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb"))
    result = subprocess.run([binary, "-d", *args], capture_output=True, timeout=20, check=True)
    return result.stdout.decode("utf-8", "replace").replace("\r", "")


LABELS = {
    "QUIC": ("Connected via QUIC", "Подключено через QUIC"),
    "HTTPS": ("Connected via HTTPS", "Подключено через HTTPS"),
    "RECOVERING": ("Reconnecting…", "Восстановление…"),
    "CONNECTING": ("Connecting…", "Подключение…"),
    "VERIFYING": ("Verifying connection…", "Проверка соединения…"),
    "WAIT_NETWORK": ("Waiting for physical network…", "Ожидание мобильной сети или Wi-Fi…"),
    "RESTRICTED": ("Access restricted", "Доступ ограничен"),
    "QUOTA": ("Traffic used up", "Трафик исчерпан"),
    "PAUSED": ("Retries paused", "Повторы остановлены"),
    "FAILED": ("Connection failed", "Сбой подключения"),
    "READY": ("Ready", "Готово"),
    "STOPPING": ("Disconnecting…", "Отключение…"),
}


def card(xml):
    tree = ET.fromstring(xml[xml.index("<hierarchy"):xml.rindex("</hierarchy>") + 12])
    items = [n for n in tree.iter("node") if n.get("package") == PACKAGE]
    titles = [n.get("text", "").split("\n", 1)[0].strip() for n in items
              if n.get("class") == "android.widget.TextView" and n.get("clickable") == "true"]
    states = [code for title in titles for code, labels in LABELS.items() if title in labels]
    enabled = [n for n in items if n.get("enabled") == "true"]
    buttons = {n.get("text") for n in enabled if n.get("class") == "android.widget.Button"}
    return {"state": states[0] if len(states) == 1 else "UNKNOWN",
            "stop": bool(buttons & {"Stop", "Стоп", "Disconnect", "Отключиться",
                                     "Stop connection", "Остановить подключение"}),
            "check_access": bool(buttons & {"Check access", "Проверить доступ"}),
            "reconnect": any(n.get("content-desc") in ("Reconnect", "Переподключиться") for n in enabled)}


def ui_sample():
    try:
        focus = re.search(r"mCurrentFocus=([^\n]+)", adb("shell", "dumpsys", "window"))
        if not focus or PACKAGE + "/" not in focus[1]:
            return {"state": "NOT_VISIBLE"}
        return card(adb("shell", "-tt", "uiautomator", "dump", "/dev/tty"))
    except (ValueError, ET.ParseError, subprocess.SubprocessError):
        return {"state": "UNAVAILABLE"}


def sample(previous, ui):
    services = adb("shell", "dumpsys", "activity", "services", PACKAGE)
    result = {"service": "MBoxVpnService" in services, "foreground": "isForeground=true" in services}
    processes = {}
    for line in adb("shell", "ps", "-A", "-o", "NAME,PID,UID,RSS").splitlines():
        fields = line.split()
        if len(fields) == 4 and fields[1].isdigit() and fields[3].isdigit():
            name, pid, uid, rss = fields
            processes.setdefault(name.rsplit("/", 1)[-1], []).append((uid, pid, int(rss)))
    app = processes.get(PACKAGE, [])
    for label, name in (("app", PACKAGE), ("core", "libmbox.so"), ("quic", "libmboxquic.so")):
        matches = [(pid, rss) for uid, pid, rss in processes.get(name, []) if any(a[0] == uid for a in app)]
        if matches:
            ids = {p for p, _ in matches}
            result[label] = {"count": len(ids), "rss_kib": sum(rss for _, rss in matches),
                             "changed": label in previous and previous[label] != ids}
            previous[label] = ids
    if ui:
        result["card"] = ui_sample()
    return result


def observe(apk, seconds, ui):
    if adb("get-state").strip() != "device":
        raise ValueError("One authorized USB device required")
    paths = adb("shell", "pm", "path", PACKAGE).splitlines()
    if len(paths) != 1 or not re.fullmatch(r"package:/data/app/[A-Za-z0-9_./~+=-]+/base\.apk", paths[0]):
        raise ValueError("Expected standalone MBox APK")
    digest = adb("shell", "sha256sum", paths[0][8:]).split()[0]
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Cannot identify APK")
    if apk and hashlib.sha256(apk.read_bytes()).hexdigest() != digest:
        raise ValueError("Installed APK differs from reference")
    api = adb("shell", "getprop", "ro.build.version.sdk").strip()
    result = {"apk_sha256": digest, "reference_checked": bool(apk),
              "api": int(api) if re.fullmatch("[0-9]{2}", api) else None, "samples": []}
    previous = {}
    start = time.monotonic()
    while True:
        point = {"at_ms": round((time.monotonic() - start) * 1000)}
        try:
            point.update(sample(previous, ui))
        except subprocess.SubprocessError:
            point["usb_interrupted"] = True
        result["samples"].append(point)
        if point.get("usb_interrupted") or time.monotonic() - start >= seconds:
            return result
        time.sleep(min(3, max(0, seconds - (time.monotonic() - start))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--events", type=Path, help="MBox-events TXT exported by the app")
    mode.add_argument("--usb", action="store_true", help="read-only ADB check, USB only")
    parser.add_argument("--all", action="store_true", help="include older VPN starts in the journal")
    parser.add_argument("--apk", type=Path, help="compare installed base.apk with trusted signed APK")
    parser.add_argument("--watch", type=int, default=0, help="USB observation in seconds (0-900)")
    parser.add_argument("--ui", action="store_true", help="also read MBox card while in foreground")
    parser.add_argument("--out", type=Path, help="write new JSON file instead of stdout")
    args = parser.parse_args()
    if args.events and (args.apk or args.ui or args.watch) or args.usb and args.all or not 0 <= args.watch <= 900:
        parser.error("Use --all with --events; --apk, --ui and --watch 0..900 with --usb")
    if args.events:
        if args.events.stat().st_size > 4 * 1024 * 1024:
            raise ValueError("Unexpected journal size")
        data = analyze(args.events.read_text(encoding="utf-8-sig"), args.all)
    else:
        data = observe(args.apk, args.watch, args.ui)
    if args.out:
        with os.fdopen(os.open(args.out, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print("Saved JSON.", data.get("wake_summary", f"Samples: {len(data.get('samples', []))}"))
    else:
        print(json.dumps(data, indent=2))


if __name__ == "__main__":
    try:
        main()
    except FileExistsError:
        sys.exit("Output already exists. Choose a new filename.")
    except (OSError, ValueError, IndexError, subprocess.SubprocessError) as error:
        sys.exit(f"Check incomplete: {type(error).__name__}. Check input, USB authorization and APK match.")
