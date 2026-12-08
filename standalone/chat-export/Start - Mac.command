#!/bin/zsh
# Claude Chat Export launcher for macOS.
cd "$(dirname "$0")" || exit 1
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin"
check='import sys; sys.exit(sys.version_info < (3, 11))'
for py in python3.14 python3.13 python3.12 python3.11; do
  command -v $py >/dev/null 2>&1 && $py -c "$check" 2>/dev/null && exec $py app/export_chat.py "$@"
done
command -v uv >/dev/null 2>&1 && exec uv run --script app/export_chat.py "$@"
command -v python3 >/dev/null 2>&1 && python3 -c "$check" 2>/dev/null && exec python3 app/export_chat.py "$@"
echo "Python 3.11 or newer is needed (free, one-time install):"
echo "https://www.python.org/downloads/"
echo "Install it, then open this file again."
open "https://www.python.org/downloads/"
read -k1 "?Press any key to close."
