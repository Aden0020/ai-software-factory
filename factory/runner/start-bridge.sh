#!/usr/bin/env bash
# Convenience launcher for bridge.py.
#
# Reads GITHUB_TOKEN from the environment if already exported, otherwise from
# a plain text file at ~/.ai-software-factory-github-token (create it with
# any text editor - the file should contain nothing but the token). This
# avoids a hidden-input terminal prompt, where a stray clipboard paste is
# easy to get wrong without noticing.
#
# Either way, the token is checked against GitHub's own API before the
# bridge starts, so you get an immediate, clear pass/fail instead of finding
# out only after a real run fails.
set -euo pipefail

TOKEN_FILE="$HOME/.ai-software-factory-github-token"

if [ -z "${GITHUB_TOKEN:-}" ]; then
  if [ -f "$TOKEN_FILE" ]; then
    GITHUB_TOKEN="$(cat "$TOKEN_FILE")"
  else
    echo "No GitHub token found."
    echo
    echo "Create a plain text file at exactly this path:"
    echo "  $TOKEN_FILE"
    echo "containing nothing but your GitHub token (starts with github_pat_)."
    echo
    echo "Easiest way: open TextEdit -> Format menu -> Make Plain Text -> paste"
    echo "the token -> Cmd+Shift+S -> save as that exact path (type the full"
    echo "path including the leading dot into the Save As field)."
    echo
    echo "Then run this script again."
    exit 1
  fi
fi

GITHUB_TOKEN="$(printf '%s' "$GITHUB_TOKEN" | tr -d '[:space:]')"
export GITHUB_TOKEN

echo "Checking the token against GitHub..."
response="$(curl -s -H "Authorization: Bearer $GITHUB_TOKEN" https://api.github.com/user)"
login="$(printf '%s' "$response" | python3 -c "import json,sys
try:
    print(json.load(sys.stdin).get('login',''))
except Exception:
    print('')" 2>/dev/null || true)"

if [ -z "$login" ]; then
  echo "GitHub rejected this token:"
  echo "$response"
  echo
  echo "Check that $TOKEN_FILE contains only the token itself, nothing else,"
  echo "and that the token hasn't been regenerated again since you saved it."
  exit 1
fi

echo "Token works - signed in as @$login"
exec python3 "$(dirname "${BASH_SOURCE[0]}")/bridge.py"
