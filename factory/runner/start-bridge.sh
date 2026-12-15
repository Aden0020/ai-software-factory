#!/usr/bin/env bash
# Convenience launcher for bridge.py. Prompts for GITHUB_TOKEN privately
# (hidden input, this shell only) if it isn't already exported, then starts
# the bridge in the foreground. Leave this running for as long as you want
# Basic B active; Ctrl-C stops it.
set -euo pipefail

if [ -z "${GITHUB_TOKEN:-}" ]; then
  read -r -s -p "GitHub token (same fine-grained PAT as the n8n credential): " GITHUB_TOKEN
  echo
  export GITHUB_TOKEN
fi

exec python3 "$(dirname "${BASH_SOURCE[0]}")/bridge.py"
