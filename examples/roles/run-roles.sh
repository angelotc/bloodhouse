#!/usr/bin/env bash
# Scan anon, free, and paid roles with bloodhouse, then compare them.
#
# Usage:
#   ./run-roles.sh https://example.com
#
# Keep state files and scan outputs out of git (.gitignore):
#   states/
#   runs/
#   *.storageState.json
#   *.scan.json
#
# Save one baseline per role (anon.json, free.json, paid.json) and pass the
# previous deploy's files via PREV_DIR so --against only reports regressions.
set -euo pipefail

SITE="${1:-${SITE:-}}"
if [[ -z "$SITE" ]]; then
  echo "usage: $0 https://example.com" >&2
  exit 2
fi

BH="${BH:-dist/bh}"
STATES="${STATES:-states}"
RUNS="${RUNS:-runs/roles}"
PREV_DIR="${PREV_DIR:-}"
ALSO="${ALSO:-/dashboard,/settings}"
SKIP="${SKIP:-/admin/*,/3d/*}"

mkdir -p "$RUNS"

failed=0

run_role() {
  local role="$1"
  local state_file="$2"
  local out="$RUNS/${role}.json"
  local args=("scan" "$SITE" "--also" "$ALSO" "--skip" "$SKIP" "-o" "$out")

  if [[ -n "$state_file" ]]; then
    if [[ ! -f "$state_file" ]]; then
      echo "missing state file for $role: $state_file" >&2
      exit 2
    fi
    args+=("--state" "$state_file")
  fi

  if [[ -n "$PREV_DIR" && -f "$PREV_DIR/${role}.json" ]]; then
    args+=("--against" "$PREV_DIR/${role}.json")
  fi

  echo "==> scanning role: $role"
  if ! "$BH" "${args[@]}"; then
    failed=1
  fi
}

run_role "anon" ""
run_role "free" "$STATES/free.json"
run_role "paid" "$STATES/paid.json"

diff_args=("diff-roles" "free=$RUNS/free.json" "paid=$RUNS/paid.json" "-o" "$RUNS/free-vs-paid.json")
if [[ -n "$PREV_DIR" && -f "$PREV_DIR/free-vs-paid.json" ]]; then
  diff_args+=("--against" "$PREV_DIR/free-vs-paid.json")
fi

echo "==> comparing roles: free vs paid"
if ! "$BH" "${diff_args[@]}"; then
  failed=1
fi

exit "$failed"
