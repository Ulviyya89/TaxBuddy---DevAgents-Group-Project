#!/usr/bin/env bash
# Stop hook: before Claude ends its turn, run lint and tests if the working tree has
# changes. On failure, exit 2 — Claude Code sends stderr back to Claude as the reason
# it can't finish yet, and Claude keeps working. Claude Code stops honoring the block
# after 8 consecutive blocks with no tool call in between.
#
# No-op until scripts/lint and scripts/test are wired (stubs carry a TODO marker).
set -uo pipefail
cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}" || exit 0

grep -q "TODO(scripts/" scripts/lint scripts/test 2>/dev/null && exit 0
[ -n "$(git status --porcelain 2>/dev/null)" ] || exit 0

if ! output=$({ ./scripts/lint && ./scripts/test; } 2>&1); then
  {
    echo "Lint or tests fail on the current changes. Fix them before finishing:"
    printf '%s\n' "$output" | tail -n 60
  } >&2
  exit 2
fi
exit 0
