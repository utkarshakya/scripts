# MyScripts 🛠️

A collection of personal utility scripts for development, automation, and system management.

## 📂 Contents

| Tool | Description |
| :--- | :--- |
| **[Android APK Tools](android-apk-tools/README.md)** | Cross-platform CLI to open, rename, locate, and install the latest built Android APK. |
| **[Auto Pull from GitHub](auto-pull-from-github/README.md)** | Automatically fetch and pull updates for all Git repositories in a folder. |
| **[Data Toolbox](data-toolbox/README.md)** | Utilities for converting CSV to JSON and paginating large JSON files. |
| **[Run ADB Headless](run-adb-headless/README.md)** | Interactive ADB device manager: connect, pair, and inspect devices via Wireless Debugging. |
| **[Universal Script Runner](universal-script-runner/README.md)** | Run any script (Python, Node, Bash) on multiple files in a directory. |
| **[Git Branch Size](git_branch_size.py)** | Print file count and size per branch (local + remote), largest first. |

## 🚀 Setup & Usage

Each tool has its own `README.md` with detailed usage instructions — the table above links straight to them. Every sub-README links back here.

Quick start for the most-used tools:

```bash
# Latest APK in a project (path / open / rename / install)
python android-apk-tools/apk_tools.py path

# ADB device manager (menu-driven)
python run-adb-headless/adb_manager.py

# Analyze branch sizes in the current repo
python git_branch_size.py
```

### Prerequisites
*   Python 3.8+
*   Git
*   (Optional) Node.js for some scripts
*   (Optional) Android SDK Platform Tools for the ADB/APK tools — found automatically from `PATH` or `ANDROID_HOME`

## 🗂️ Local data policy

This repository contains **scripts only** — no build artifacts (`build/`, `dist/`, `*.egg-info/`) are ever created here, and runtime data (logs, device IPs) is stored in the OS per-user data directory, never inside the project. See the root `.gitignore`.

## 🔒 Project Specific Scripts
Some scripts are project-specific (e.g., `android_build.py`, `schooldriver_logs.py`) and are kept in the `project_specific/` directory. This directory is **ignored** by Git to keep the repository clean and portable.

## 🤝 Contributing
Feel free to open issues or submit PRs if you have ideas for new scripts or improvements!
