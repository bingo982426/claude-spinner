#!/usr/bin/env bash
# Restore the spinnerVerbs value that existed before Claude Spinner was installed.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python3 "$ROOT/scripts/claude-spinner.py" --remove
