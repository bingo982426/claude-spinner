#!/usr/bin/env bash
# Claude Spinner installer.
# Installs only the playful Claude Code spinner. It does not install a greeting,
# a statusline, assets, or a shell startup hook.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LANG_VALUE=""

usage() {
  cat <<'EOF'
Usage: bash scripts/install.sh [--lang zh|en|both]

  --lang zh     Chinese verbs      🥐 烘焙
  --lang en     English verbs      🥐 Baking
  --lang both   Both               🥐 烘焙 · Baking

Without --lang, a re-install keeps the language saved by the previous install;
a first install uses English.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --lang)
      [[ $# -ge 2 ]] || { echo '--lang needs zh, en, or both.' >&2; exit 2; }
      LANG_VALUE="$2"
      shift 2
      ;;
    --lang=*) LANG_VALUE="${1#--lang=}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'Unknown argument: %s\n' "$1" >&2; exit 2 ;;
  esac
done

if [[ -n "$LANG_VALUE" ]]; then
  LANG_KEY="$(printf '%s' "$LANG_VALUE" | tr '[:upper:]' '[:lower:]')"
  case "$LANG_KEY" in
    zh|cn|chinese|中文|en|english|英文|both|bilingual|中英) ;;
    *) printf 'Unknown language: %s (use zh, en, or both).\n' "$LANG_VALUE" >&2; exit 2 ;;
  esac
fi

command -v python3 >/dev/null || { echo 'Python 3.8 or newer is required. See README.' >&2; exit 1; }
python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' \
  || { echo 'Python 3.8 or newer is required; found:' "$(python3 -V 2>&1)" >&2; exit 1; }
[[ -f "$ROOT/scripts/claude-spinner.py" ]] || { echo 'scripts/claude-spinner.py is missing.' >&2; exit 1; }

TARGET="$HOME/.config/claude-spinner"
mkdir -p "$TARGET"
cp "$ROOT/scripts/claude-spinner.py" "$TARGET/claude-spinner.py"
if [[ -n "$LANG_VALUE" ]]; then
  python3 "$TARGET/claude-spinner.py" --install --lang "$LANG_VALUE"
else
  python3 "$TARGET/claude-spinner.py" --install
fi
