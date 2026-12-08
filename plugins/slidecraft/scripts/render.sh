#!/usr/bin/env bash
# Superseded: use the cross-platform scripts/render.py (same arguments, works on macOS and Windows).
exec python3 "$(dirname "$0")/render.py" "$@"
