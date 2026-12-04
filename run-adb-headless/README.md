# Android ADB Device Manager

> 📂 Back to the [main README](../README.md)

Interactive, cross-platform (Windows, macOS, Linux) Python utility for working with **ADB** (Android Debug Bridge): list devices, inspect the active phone or tablet, restart or reset ADB, and use **Wireless Debugging** (pair + connect by IP and port).

Run it once and drive everything from a numbered **main menu** in the terminal.

Zero external dependencies (Python 3.8+ standard library only) and **zero build steps** — no `pip install`, so no build folders ever appear in this project.

---

## What it does

| Menu | Action |
|------|--------|
| **1. Auto Connect Device** | Restarts the ADB server, reconnects every saved device from `devices.json`, also tries endpoints discovered via mDNS (Wireless Debugging), then polls `adb devices` up to five times to detect a ready device. |
| **2. Manual Connect** | Prompts for **IP** and **port**, validates them, runs `adb connect IP:PORT`, and **saves the address** for future auto-connects. |
| **3. Pair Wireless Device** | Walks you through **Wireless Debugging → Pair device with pairing code**, then runs `adb pair IP:PORT CODE` and remembers the IP. |
| **4. Show Connected Devices** | Runs `adb devices -l` and prints a readable card per device (model, USB vs wireless, address, status). |
| **5. Disconnect Device** | Disconnects a selected wireless device. |
| **6. Show Device Information** | Uses the first selected **ready** device and prints manufacturer, model, Android version, codename, and battery level via `adb shell` / `dumpsys`. |
| **7. Restart ADB** | `adb kill-server` then `adb start-server`. |
| **8. Exit** | Quits the program. |

After most actions the script waits for **Enter** before returning to the menu. Success, warning, and error lines are also appended to a log file (see below).

---

## Requirements

- **Python** 3.8+ (tested with 3.14)
- **[Android SDK Platform Tools](https://developer.android.com/tools/releases/platform-tools)** — `adb` is found automatically from `PATH`, `ANDROID_SDK_ROOT` / `ANDROID_HOME`, or the default SDK install location for your OS. If none is found, the program prints install instructions and exits.
- For wireless workflows: **Android 11+** with **Developer options → Wireless debugging** enabled (pair once, then connect using the IP and ports shown on the device)

---

## Run

From the project directory:

```bash
python adb_manager.py
```

The program exits cleanly (no traceback) on `Ctrl+C` or a closed stdin, so it is safe to run from any terminal or pipe input into it.

---

## Typical wireless workflow

1. On the phone: enable **Wireless debugging** and use **Pair device with pairing code** when the tool asks you to pair.
2. In the app: choose **3**, enter **IP**, **pairing port**, and **6-digit code** from the phone.
3. On the phone: note the **IP** and **port** on the main Wireless debugging screen for normal TCP connections.
4. Choose **2** and enter that **IP** and **port** to run `adb connect` — the address is saved automatically.

If the device was already paired and the network is stable, **1** may pick it up after a server refresh without typing IP/port again.

---

## Local data (kept on this device only)

Runtime data is written to a **per-user OS data directory**, never inside the project folder:

| OS | Location |
|----|----------|
| Windows | `%LOCALAPPDATA%\adb-manager` |
| macOS | `~/Library/Application Support/adb-manager` |
| Linux | `~/.local/state/adb-manager` (or `$XDG_STATE_HOME/adb-manager`) |

Files:

- **`devices.json`** — saved device addresses used by Auto Connect. Older versions stored this next to the script; on first run it is migrated automatically.
- **`adb_manager.log`** — human-readable log mirroring the on-screen `[INFO]`, `[SUCCESS]`, `[WARNING]`, and `[ERROR]` messages.

Nothing here is committed to git: both names are listed in `.gitignore`.

---

## Global terminal access (Run from anywhere)

### macOS / Linux (`~/.zshrc` or `~/.bashrc`)

On macOS, the default shell is **Zsh**. The equivalent of the Windows PowerShell `$PROFILE` is **`~/.zshrc`**.

Add the following function to your `~/.zshrc` (or `~/.bashrc` if using Bash):

```zsh
# Android ADB Device Manager
adbmenu() {
    python3 "/path/to/run-adb-headless/adb_manager.py" "$@"
}
```

Reload your shell configuration:
```zsh
source ~/.zshrc
```

Then simply run:
```zsh
adbmenu
```

---

### Windows (PowerShell profile)

To run the manager from anywhere in PowerShell, add this to your profile (`$PROFILE`):

```powershell
function Invoke-AdbManager {
    python "C:\path\to\run-adb-headless\adb_manager.py" @args
}
Set-Alias adbmenu Invoke-AdbManager
```

Reload your profile:
```powershell
. $PROFILE
```

Then run `adbmenu`.

---

## License

MIT
