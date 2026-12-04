#!/usr/bin/env python3
"""Cross-platform CLI to locate, open, rename, and install the latest Android APK."""

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Dict, List, Optional, Tuple

APK_OUTPUT_CANDIDATES = [
    ("android", "app", "build", "outputs", "apk"),  # React Native / Expo
    ("app", "build", "outputs", "apk"),             # Native Android
    ("build", "app", "outputs", "flutter-apk"),     # Flutter
    ("build", "app", "outputs", "apk"),             # Flutter fallback
]

ROOT_MARKERS = (
    "package.json",
    "pubspec.yaml",
    "settings.gradle",
    "settings.gradle.kts",
    ".git",
)


def fail(message: str, code: int = 1) -> None:
    print(message, file=sys.stderr)
    sys.exit(code)


def find_adb() -> Optional[str]:
    """Locate adb: PATH first, then ANDROID_SDK_ROOT / ANDROID_HOME,
    then the default SDK install location for the current OS."""
    found = shutil.which("adb")
    if found:
        return found

    exe = "adb.exe" if os.name == "nt" else "adb"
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


def find_project_root(start_dir: Path) -> Path:
    """Walk upward from start_dir to find the nearest project root."""
    current = start_dir.resolve()
    while True:
        if any((current / marker).exists() for marker in ROOT_MARKERS):
            return current
        if current.parent == current:
            return start_dir.resolve()
        current = current.parent


def get_project_name(project_root: Path) -> str:
    """Detect project name from package.json, pubspec.yaml, settings.gradle(.kts), or folder name."""
    pkg_path = project_root / "package.json"
    if pkg_path.is_file():
        try:
            data = json.loads(pkg_path.read_text(encoding="utf-8"))
            name = data.get("name")
            if name:
                return re.sub(r"^@[^/]+/", "", str(name))
        except (OSError, ValueError):
            pass

    pubspec_path = project_root / "pubspec.yaml"
    if pubspec_path.is_file():
        try:
            content = pubspec_path.read_text(encoding="utf-8")
            match = re.search(r"^name:\s*['\"]?([a-zA-Z0-9_-]+)['\"]?", content, re.MULTILINE)
            if match:
                return match.group(1)
        except OSError:
            pass

    for gradle_file in ("settings.gradle", "settings.gradle.kts"):
        gradle_path = project_root / gradle_file
        if gradle_path.is_file():
            try:
                content = gradle_path.read_text(encoding="utf-8")
                match = re.search(r"rootProject\.name\s*=\s*['\"]([^'\"]+)['\"]", content)
                if match:
                    return match.group(1)
            except OSError:
                pass

    return project_root.name or "app"


def get_all_apks(project_root: Path) -> List[Dict]:
    """Find all .apk files in standard output directories under project_root."""
    apks: List[Dict] = []
    for segments in APK_OUTPUT_CANDIDATES:
        base_dir = project_root.joinpath(*segments)
        if not base_dir.is_dir():
            continue
        for file_path in base_dir.rglob("*"):
            if file_path.is_file() and file_path.suffix.lower() == ".apk":
                apks.append(
                    {
                        "path": file_path,
                        "mtime": file_path.stat().st_mtime,
                        "base_output_dir": base_dir,
                    }
                )
    return apks


def get_latest_apk(project_root: Path, build_type_filter: Optional[str]) -> Dict:
    """Return the most recently modified APK matching an optional build type filter."""
    apks = get_all_apks(project_root)
    if build_type_filter:
        target = build_type_filter.lower()
        filtered = []
        for item in apks:
            rel = str(item["path"].relative_to(item["base_output_dir"])).lower()
            parts = [p.lower() for p in item["path"].relative_to(item["base_output_dir"]).parts]
            if target in parts[:-1] or target in item["path"].name.lower() or target in rel:
                filtered.append(item)
        apks = filtered

    if not apks:
        scope = f" ({build_type_filter})" if build_type_filter else ""
        fail(f"No APKs found{scope} in {project_root}. Build one first.")

    apks.sort(key=lambda item: item["mtime"], reverse=True)
    return apks[0]


def get_build_metadata(apk_info: Dict) -> Tuple[Optional[str], str]:
    """Extract flavor (if any) and build_type (debug/release) from the APK's relative path."""
    rel_dir = apk_info["path"].parent.relative_to(apk_info["base_output_dir"])
    parts = [p for p in rel_dir.parts if p and p != "."]
    name_lower = apk_info["path"].name.lower()

    build_type = "debug" if (any(p.lower() == "debug" for p in parts) or "debug" in name_lower) else "release"
    flavor_parts = [p for p in parts if p.lower() not in ("debug", "release")]
    flavor = "_".join(flavor_parts) if flavor_parts else None
    return flavor, build_type


def open_folder_cross_platform(folder: Path) -> None:
    if sys.platform == "win32":
        os.startfile(str(folder))  # type: ignore[attr-defined]
        return

    cmd = "open" if sys.platform == "darwin" else "xdg-open"
    try:
        result = subprocess.run([cmd, str(folder)], check=False)
        sys.exit(result.returncode)
    except OSError as exc:
        fail(f"Failed to open folder with '{cmd}': {exc}")


def cmd_open(project_root: Path, build_type_filter: Optional[str]) -> None:
    latest = get_latest_apk(project_root, build_type_filter)
    folder = latest["path"].parent
    print(f"Opening: {folder}")
    open_folder_cross_platform(folder)


def cmd_path(project_root: Path, build_type_filter: Optional[str]) -> None:
    latest = get_latest_apk(project_root, build_type_filter)
    print(latest["path"])


def cmd_rename(project_root: Path, build_type_filter: Optional[str]) -> None:
    latest = get_latest_apk(project_root, build_type_filter)
    project_name = get_project_name(project_root)
    flavor, build_type = get_build_metadata(latest)

    now = datetime.now()
    month = now.strftime("%b")
    day = now.strftime("%d")

    label_parts = [part for part in (project_name, flavor, build_type, month, day) if part]
    new_name = f"{'_'.join(label_parts)}.apk"
    new_path = latest["path"].parent / new_name

    if latest["path"] == new_path:
        print(f"Already named: {new_name}")
        return

    if new_path.exists():
        new_path.unlink()

    latest["path"].rename(new_path)
    print(f"Renamed to: {new_name}")


def cmd_install(project_root: Path, build_type_filter: Optional[str]) -> None:
    latest = get_latest_apk(project_root, build_type_filter)
    adb = find_adb()
    if not adb:
        fail(
            "adb not found. Install Android SDK Platform Tools and ensure adb is "
            "on your PATH, or set ANDROID_HOME / ANDROID_SDK_ROOT.\n"
            "https://developer.android.com/tools/releases/platform-tools"
        )
    print(f"Installing: {latest['path']}")
    try:
        result = subprocess.run([adb, "install", "-r", str(latest["path"])], check=False)
        sys.exit(result.returncode)
    except OSError as exc:
        fail(f"Failed to run adb: {exc}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="apk-tools",
        description="Cross-platform Android APK helper",
    )
    parser.add_argument(
        "command",
        choices=["open", "rename", "path", "install"],
        help="Action to perform on the latest APK",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--debug", action="store_true", help="Filter to debug APKs only")
    group.add_argument("--release", action="store_true", help="Filter to release APKs only")
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path.cwd(),
        help="Target project directory (default: current working directory)",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    build_type_filter = "debug" if args.debug else ("release" if args.release else None)
    project_root = find_project_root(args.dir)

    if args.command == "open":
        cmd_open(project_root, build_type_filter)
    elif args.command == "rename":
        cmd_rename(project_root, build_type_filter)
    elif args.command == "path":
        cmd_path(project_root, build_type_filter)
    elif args.command == "install":
        cmd_install(project_root, build_type_filter)


if __name__ == "__main__":
    main()
