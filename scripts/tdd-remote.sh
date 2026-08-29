#!/usr/bin/env bash
# Attach-or-create the tdd tmux session and run tdd-interview with remaining args.
set -euo pipefail

export PATH="${HOME}/.local/bin:${PATH}"

SESSION_NAME="tdd"

if ! command -v tmux >/dev/null 2>&1; then
  echo "tmux 이 없습니다." >&2
  exit 1
fi
if ! command -v tdd-interview >/dev/null 2>&1; then
  echo "tdd-interview 이 PATH에 없습니다. ~/.local/bin 을 확인하세요." >&2
  exit 1
fi

if [ -n "${TMUX:-}" ]; then
  current="$(tmux display-message -p '#S' 2>/dev/null || true)"
  if [ "${current}" = "${SESSION_NAME}" ]; then
    exec tdd-interview "$@"
  fi
fi

exec tmux new-session -A -s "${SESSION_NAME}" -e "PATH=${PATH}" -- tdd-interview "$@"
