#!/usr/bin/env sh
# apk-tools launcher - runs the script directly, no packaging/build steps.
exec python3 "$(dirname "$0")/apk_tools.py" "$@"
