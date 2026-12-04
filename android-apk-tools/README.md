# Android APK Tools (`apk-tools`)

> 📂 Back to the [main README](../README.md)

A cross-platform (Windows, macOS, Linux) Python CLI to locate, open, rename, and install the latest built Android `.apk` in any React Native, Expo, Flutter, or native Android project.

## Installation

Zero external dependencies (Python 3.8+ standard library only) and **zero build steps** — this project is scripts only. No `pip install`, no packaging, so no `build/`, `dist/`, or `*.egg-info/` folders are ever created in the project.

### Run directly

```bash
python apk_tools.py path
```

### Global command via shim

**Windows** — `apk-tools.cmd` is already on your PATH (`~/.local/bin`), pointing at this script:

```powershell
apk-tools path
```

If you move the repo, edit the path inside `~/.local/bin/apk-tools.cmd`.

**macOS / Linux** — symlink the provided shim:

```bash
chmod +x apk-tools.sh
ln -sf "$(pwd)/apk-tools.sh" ~/.local/bin/apk-tools
```

## Usage

Run from anywhere inside a project (or pass `--dir <path>`):

```bash
apk-tools open                 # Open the folder containing the latest APK
apk-tools rename               # Rename to <project>[_<flavor>]_<type>_<Mon>_<DD>.apk
apk-tools path                 # Print the full path to the latest APK
apk-tools install              # Install the latest APK via `adb install -r`
```

### Options

- `--debug` — Filter to debug APKs only
- `--release` — Filter to release APKs only
- `--dir <path>` — Target a specific project directory instead of the current working directory
- `-h, --help` — Show help

## adb discovery (`install`)

`adb` is located automatically, in order:

1. `PATH`
2. `$ANDROID_SDK_ROOT` / `$ANDROID_HOME` → `platform-tools/`
3. Default SDK locations:
   - Windows: `%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe`
   - macOS: `~/Library/Android/sdk/platform-tools/adb`
   - Linux: `~/Android/Sdk/platform-tools/adb`

If none is found, install instructions are printed and the command exits non-zero.

## Supported Project Layouts

Automatically searches standard APK output paths:
- `android/app/build/outputs/apk/**` (React Native / Expo, any flavor)
- `app/build/outputs/apk/**` (Native Android)
- `build/app/outputs/flutter-apk/**` and `build/app/outputs/apk/**` (Flutter)
