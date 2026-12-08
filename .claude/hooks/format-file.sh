#!/usr/bin/env bash
# PostToolUse hook (Edit|Write): format the file Claude just changed with
# ./scripts/format <file>, so formatting never depends on Claude remembering to.
#
# No-op until scripts/format is wired (the stub carries a TODO marker), for files
# outside the project, and when jq is missing.
set -uo pipefail
cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}" || exit 0

grep -q "TODO(scripts/" scripts/format 2>/dev/null && exit 0
command -v jq >/dev/null || exit 0

file=$(jq -r '.tool_input.file_path // empty')
[ -f "$file" ] || exit 0
# Compare physical paths, so symlinked project dirs (e.g. macOS /tmp → /private/tmp)
# still match and `..` segments can't escape the project.
project=$(pwd -P)
dir=$(cd "$(dirname "$file")" 2>/dev/null && pwd -P) || exit 0
file="$dir/$(basename "$file")"
case "$file" in
  "$project"/*) ;;
  *) exit 0 ;;
esac

if ! output=$(./scripts/format "$file" 2>&1); then
  {
    echo "scripts/format failed on $file:"
    printf '%s\n' "$output" | tail -n 20
  } >&2
  exit 1
fi
exit 0
