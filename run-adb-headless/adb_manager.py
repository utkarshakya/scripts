#!/usr/bin/env python3
# adb_manager.py
# Cross-platform (Windows / macOS / Linux) ADB Device Manager
# Zero dependencies: Python 3.8+ standard library only.

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

VERSION = "4.1.0"

SCRIPT_DIR = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# Local data lives in the OS per-user data dir, never inside the project.
#   Windows : %LOCALAPPDATA%\adb-manager
#   macOS   : ~/Library/Application Support/adb-manager
#   Linux   : $XDG_STATE_HOME/adb-manager  (default ~/.local/state/adb-manager)
# ---------------------------------------------------------------------------


def get_data_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        data_dir = Path(base) / "adb-manager"
    elif sys.platform == "darwin":
        data_dir = Path.home() / "Library" / "Application Support" / "adb-manager"
    else:
        base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
        data_dir = Path(base) / "adb-manager"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


DATA_DIR = get_data_dir()
LOG_FILE = DATA_DIR / "adb_manager.log"
DEVICES_FILE = DATA_DIR / "devices.json"


def migrate_legacy_data():
    """Move data files created by older versions out of the project folder."""
    for name in ("devices.json", "adb_manager.log"):
        src = SCRIPT_DIR / name
        dst = DATA_DIR / name
        if src.is_file() and not dst.exists():
            try:
                shutil.copy2(src, dst)
                src.unlink()
            except OSError:
                pass  # keep going; the file stays readable in place


# ---------------------------------------------------------------------------
# Terminal output (colors are disabled automatically when piped / not a TTY)
# ---------------------------------------------------------------------------

COLOR = sys.stdout.isatty()


def _enable_windows_ansi():
    """Turn on VT/ANSI escape processing in legacy Windows consoles."""
    if os.name != "nt" or not COLOR:
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


_enable_windows_ansi()

if COLOR:
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    BOLD = "\033[1m"
    ENDC = "\033[0m"
else:
    GREEN = YELLOW = RED = BLUE = CYAN = WHITE = BOLD = ENDC = ""


def clear_screen():
    if sys.stdout.isatty():
        os.system("cls" if os.name == "nt" else "clear")


def read_input(prompt=""):
    """input() that exits cleanly on Ctrl+C / closed stdin instead of a traceback."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print("\nExiting.")
        sys.exit(0)


def pause():
    read_input(f"\n{CYAN}Press ENTER to continue...{ENDC}")


def write_log(message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}] {message}\n")
    except OSError:
        pass  # never let logging break the UI


def log(message, level="info"):
    colors = {
        "success": GREEN,
        "error": RED,
        "warn": YELLOW,
        "info": BLUE,
    }

    label = level.upper()
    color = colors.get(level, WHITE)

    print(f"{color}[{label}]{ENDC} {message}")
    write_log(f"[{label}] {message}")


def draw_line(char="="):
    width = shutil.get_terminal_size((100, 20)).columns
    print(BOLD + char * width + ENDC)


def show_header():
    clear_screen()
    width = shutil.get_terminal_size((100, 20)).columns

    draw_line()
    print(f"{BOLD}{CYAN}{'ANDROID ADB DEVICE MANAGER'.center(width)}{ENDC}")
    print(f"{WHITE}{('Version: ' + VERSION).center(width)}{ENDC}")
    draw_line()


# ---------------------------------------------------------------------------
# adb discovery: PATH first, then ANDROID_SDK_ROOT / ANDROID_HOME,
# then the default SDK install location for the current OS.
# ---------------------------------------------------------------------------


def find_adb():
    exe = "adb.exe" if os.name == "nt" else "adb"
    found = shutil.which("adb")
    if found:
        return found

    candidates = []
    sdk = os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME")
    if sdk:
        candidates.append(Path(sdk) / "platform-tools" / exe)

    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA")
        if local:
            candidates.append(Path(local) / "Android" / "Sdk" / "platform-tools" / exe)
    elif sys.platform == "darwin":
        candidates.append(Path.home() / "Library" / "Android" / "sdk" / "platform-tools" / exe)
    else:
        candidates.append(Path.home() / "Android" / "Sdk" / "platform-tools" / exe)

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


ADB = None


def run_command(args, timeout=15):
    """Run a command as an argument list (never through a shell)."""
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return "", f"Command timed out after {timeout}s", 1
    except OSError as e:
        return "", str(e), 1


IPV4_RE = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")


def validate_address(address):
    try:
        ip, port = address.split(":")
        if not IPV4_RE.match(ip) or any(int(o) > 255 for o in ip.split(".")):
            return False
        return 1 <= int(port) <= 65535
    except (ValueError, AttributeError):
        return False


def parse_status(status):
    if status == "device":
        return f"{GREEN}READY{ENDC}"

    if status == "offline":
        return f"{YELLOW}OFFLINE{ENDC}"

    if status == "unauthorized":
        return f"{RED}UNAUTHORIZED{ENDC}"

    return f"{RED}{status.upper()}{ENDC}"


def get_devices():
    stdout, _, code = run_command([ADB, "devices", "-l"])

    if code != 0:
        return []

    devices = []

    for line in stdout.splitlines()[1:]:
        line = line.strip()

        if not line or line.startswith("*"):
            continue

        parts = line.split()

        if len(parts) < 2:
            continue

        device_id = parts[0]
        status = parts[1]

        model_match = re.search(r"model:(\S+)", line)

        model = (
            model_match.group(1).replace("_", " ")
            if model_match
            else "Unknown Device"
        )

        devices.append(
            {
                "id": device_id,
                "status": status,
                "model": model,
                "connection": (
                    "Wireless"
                    if ":" in device_id
                    or "_adb-tls-connect._tcp" in device_id
                    else "USB"
                ),
            }
        )

    return devices


# ---------------------------------------------------------------------------
# Saved devices (devices.json in the OS data dir)
#   Legacy format : {"lava": {"ip": "192.168.29.117"}}
#   Current format: {"lava": {"ip": "...", "address": "ip:port", "last_seen": "..."}}
# ---------------------------------------------------------------------------


def load_devices():
    try:
        with open(DEVICES_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_devices(devices):
    try:
        with open(DEVICES_FILE, "w", encoding="utf-8") as f:
            json.dump(devices, f, indent=2, ensure_ascii=False)
            f.write("\n")
    except OSError as e:
        log(f"Could not save devices file: {e}", "warn")


def remember_device(address):
    """Persist a successfully connected address so auto-connect can reuse it."""
    ip = address.split(":")[0]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    devices = load_devices()

    for entry in devices.values():
        if isinstance(entry, dict) and (
            entry.get("address") == address or entry.get("ip") == ip
        ):
            entry["ip"] = ip
            entry["address"] = address
            entry["last_seen"] = now
            save_devices(devices)
            return

    devices[ip] = {"ip": ip, "address": address, "last_seen": now}
    save_devices(devices)


def saved_connect_addresses():
    """Yield (name, address) for every saved device that can be re-connected.

    Entries saved by older versions only have an IP (no port); those are
    retried on the classic `adb tcpip` port 5555.
    """
    for name, entry in load_devices().items():
        if not isinstance(entry, dict):
            continue
        address = entry.get("address")
        if not address:
            ip = entry.get("ip")
            address = f"{ip}:5555" if ip else None
        if address:
            yield name, address


def mdns_connect_addresses():
    """Endpoints advertised by the phone via mDNS (Wireless Debugging, Android 11+).

    After an ADB server restart these are how devices like to be re-connected;
    `adb devices` alone will not pick them up until someone connects.
    """
    stdout, _, code = run_command([ADB, "mdns", "services"])
    if code != 0:
        return []

    addresses = []
    for line in stdout.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 3 and parts[1] == "_adb-tls-connect._tcp":
            address = parts[2]
            if address and address not in addresses:
                addresses.append(address)
    return addresses


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------


def list_devices():
    show_header()

    devices = get_devices()

    print(f"{BOLD}{CYAN}CONNECTED DEVICES{ENDC}")
    draw_line("-")

    if not devices:
        print("No connected devices found.")
        pause()
        return

    for i, device in enumerate(devices, start=1):
        print(f"[{i}] {device['model']}")
        print(f"    Status     : {parse_status(device['status'])}")
        print(f"    Connection : {device['connection']}")
        print(f"    Address    : {device['id']}")
        draw_line("-")

    pause()


def select_device():
    devices = get_devices()

    if not devices:
        return None

    print()

    for index, device in enumerate(devices, start=1):
        print(
            f"{index}. {device['model']} "
            f"({device['id']})"
        )

    choice = read_input("\nSelect device: ").strip()

    if not choice.isdigit():
        return None

    index = int(choice) - 1

    if index < 0 or index >= len(devices):
        return None

    return devices[index]


def probe_address(address, timeout=1.0):
    """Quick TCP reachability check so dead saved IPs don't stall auto-connect."""
    try:
        host, port = address.rsplit(":", 1)
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except (OSError, ValueError):
        return False


def auto_connect():
    show_header()

    log("Restarting ADB server...", "info")
    run_command([ADB, "kill-server"])
    run_command([ADB, "start-server"], timeout=30)

    # Wireless devices do NOT come back on their own after a server restart:
    # explicitly reconnect every saved address first, then scan.
    candidates = []
    for name, address in saved_connect_addresses():
        candidates.append((name, address))

    if candidates:
        log(f"Reconnecting {len(candidates)} saved device(s)...", "info")

    for name, address in candidates:
        if not probe_address(address):
            log(f"{name} ({address}): unreachable, skipped", "warn")
            continue
        stdout, stderr, code = run_command([ADB, "connect", address], timeout=5)
        message = (stdout or stderr or "").strip()
        failed = code != 0 or "failed" in message.lower() or "cannot" in message.lower()
        if failed:
            log(f"{name} ({address}): {message or 'connect failed'}", "warn")
        else:
            log(f"{name}: {message or 'Connected.'}", "success")

    attempted_mdns = set()
    for attempt in range(1, 6):
        print(f"Scanning... ({attempt}/5)")
        time.sleep(1.5)

        # mDNS discovery only populates a few seconds after start-server,
        # so keep checking each pass and connect to newly found endpoints.
        for address in mdns_connect_addresses():
            if address in attempted_mdns:
                continue
            attempted_mdns.add(address)
            stdout, stderr, code = run_command([ADB, "connect", address], timeout=5)
            message = (stdout or stderr or "").strip()
            if code == 0 and "failed" not in message.lower():
                log(f"mDNS ({address}): {message or 'Connected.'}", "success")
            else:
                log(f"mDNS ({address}): {message or 'connect failed'}", "warn")

        if get_devices():
            log("Device detected.", "success")
            pause()
            return

    log("No device detected.", "warn")
    pause()


def manual_connect():
    show_header()

    address = read_input("Enter Device Address (IP:PORT): ").strip()

    if not validate_address(address):
        log("Invalid address format.", "error")
        pause()
        return

    stdout, stderr, code = run_command([ADB, "connect", address])
    message = (stdout or stderr or "").strip()

    if code == 0 and "failed" not in message.lower():
        log(message or "Connected.", "success")
        remember_device(address)
        log(f"Saved {address} for future auto-connect.", "info")
    else:
        log(message or "Connect failed.", "error")

    pause()


def pair_device():
    show_header()

    print("Example: 192.168.1.20:37123 123456\n")

    pair_input = read_input("Enter Pairing Details (IP:PORT CODE): ").strip()

    parts = pair_input.split()
    if len(parts) != 2:
        log("Invalid format.", "error")
        pause()
        return

    address, code = parts

    if not validate_address(address):
        log("Invalid address.", "error")
        pause()
        return

    if not code.isdigit():
        log("Pairing code must be numeric.", "error")
        pause()
        return

    stdout, stderr, result = run_command([ADB, "pair", address, code])
    message = (stdout or stderr or "").strip()

    if result == 0 and "failed" not in message.lower():
        log(message, "success")
        # The pairing port differs from the connect port: remember the IP only
        # and let the user run Manual Connect with the regular wireless port.
        ip = address.split(":")[0]
        devices = load_devices()
        if ip not in devices:
            devices[ip] = {"ip": ip}
            save_devices(devices)
        log("Now run 'Manual Connect' with the IP and port shown on the "
            "Wireless debugging screen.", "info")
    else:
        log(message or "Pairing failed.", "error")

    pause()


def disconnect_device():
    show_header()

    wireless_devices = [
        d for d in get_devices()
        if d["connection"] == "Wireless"
    ]

    if not wireless_devices:
        log("No wireless devices connected.", "warn")
        pause()
        return

    for index, device in enumerate(wireless_devices, start=1):
        print(f"{index}. {device['model']} ({device['id']})")

    choice = read_input("\nSelect device to disconnect: ").strip()

    if not choice.isdigit():
        log("Invalid selection.", "error")
        pause()
        return

    idx = int(choice) - 1

    if idx < 0 or idx >= len(wireless_devices):
        log("Invalid selection.", "error")
        pause()
        return

    device = wireless_devices[idx]

    stdout, stderr, code = run_command([ADB, "disconnect", device["id"]])

    if code == 0:
        log(stdout or "Disconnected.", "success")
    else:
        log(stderr or stdout, "error")

    pause()


def show_device_info():
    show_header()

    device = select_device()

    if not device:
        log("No valid device selected.", "warn")
        pause()
        return

    device_id = device["id"]

    props = [
        ("Manufacturer", "ro.product.manufacturer"),
        ("Model", "ro.product.model"),
        ("Android Version", "ro.build.version.release"),
        ("Device Name", "ro.product.device"),
    ]

    print()

    for label, prop in props:
        stdout, _, _ = run_command([ADB, "-s", device_id, "shell", "getprop", prop])
        print(f"{label:<18}: {stdout}")

    battery_out, _, _ = run_command([ADB, "-s", device_id, "shell", "dumpsys", "battery"])
    level_match = re.search(r"level:\s*(\d+)", battery_out)
    if level_match:
        print(f"{'Battery':<18}: {level_match.group(1)}%")
    else:
        print(f"{'Battery':<18}: unknown")

    pause()


def restart_adb():
    show_header()

    log("Stopping server...", "info")
    run_command([ADB, "kill-server"])

    log("Starting server...", "info")
    run_command([ADB, "start-server"], timeout=30)

    log("ADB restarted successfully.", "success")

    pause()


def show_menu():
    show_header()

    print("1. Auto Connect Device")
    print("2. Manual Connect")
    print("3. Pair Wireless Device")
    print("4. Show Connected Devices")
    print("5. Disconnect Device")
    print("6. Show Device Information")
    print("7. Restart ADB")
    print("8. Exit")

    draw_line("-")


def main():
    global ADB

    migrate_legacy_data()

    ADB = find_adb()
    if not ADB:
        print("adb not found.")
        print()
        print("Install Android SDK Platform Tools and make sure `adb` is on your PATH:")
        print("  https://developer.android.com/tools/releases/platform-tools")
        print()
        print("Alternatively set ANDROID_HOME / ANDROID_SDK_ROOT to your SDK folder.")
        return 1

    try:
        while True:
            show_menu()

            choice = read_input("Enter Selection: ").strip()

            if choice == "1":
                auto_connect()
            elif choice == "2":
                manual_connect()
            elif choice == "3":
                pair_device()
            elif choice == "4":
                list_devices()
            elif choice == "5":
                disconnect_device()
            elif choice == "6":
                show_device_info()
            elif choice == "7":
                restart_adb()
            elif choice == "8":
                break
            else:
                log("Invalid selection.", "warn")
                pause()
    except KeyboardInterrupt:
        print("\nExiting.")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
