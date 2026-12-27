#!/usr/bin/env bash
# verify.sh — single validation gate for code and inspected artifacts.
# Usage: ./scripts/verify.sh [all|static|unit|integration|quality FILE ...]
# Result: last line "VERIFY: PASS" or "VERIFY: FAIL" + exit code.
#
# Detects the stack present automatically. Deliberately compact output: the
# consumer is an agent, not a human — every superfluous line is burned tokens.

set -uo pipefail
# shellcheck source=lib_paths.sh
source "$(dirname "$0")/lib_paths.sh"
cd "$KEEL_PROJECT" || exit 1

MODE="${1:-all}"
if [[ $# -gt 0 ]]; then shift; fi
case "$MODE" in
  quality) ;;
  all|static|unit|integration) [[ $# -eq 0 ]] || { echo "VERIFY: FAIL (unexpected arguments)"; exit 2; } ;;
  *) echo "VERIFY: FAIL (unknown mode: $MODE)"; exit 2 ;;
esac
FAIL=0
mkdir -p logs/agent

step() { printf '\n── %s\n' "$1"; }
has()  { command -v "$1" >/dev/null 2>&1; }
run()  { echo "  \$ $*"; "$@" || FAIL=1; }

# Stack detection
PY=0; JS=0
[[ -f pyproject.toml || -f setup.py || -f requirements.txt || -n "$(ls -1 ./*.py 2>/dev/null)" ]] && PY=1
# The pack's OMP discovery manifest has no JS toolchain. Other projects
# (including ones using Keel as an external plugin) keep normal JS checks.
if [[ -f package.json ]]; then
  JS=1
  if [[ -f adapters/omp/keel.mjs ]] && grep -q '^  "name": "keel-omp",$' package.json; then
    JS=0
  fi
fi

# ─────────────────────────────── STATIC ANALYSIS ───────────────────────────────
if [[ "$MODE" == "static" || "$MODE" == "all" ]]; then
  step "Static analysis"
  if [[ $PY -eq 1 ]]; then
    has ruff  && run ruff check . --output-format=concise
    has mypy  && run mypy . --no-error-summary
  fi
  if [[ $JS -eq 1 ]]; then
    has npx && [[ -f tsconfig.json ]] && run npx --no-install tsc --noEmit --pretty false
    has npx && run npx --no-install eslint . --format=compact
  fi
  # Plan graph (SOP-8): cycles, inconsistent groups, tasks without verification or contract.
  if [[ -f PLAN.md ]] && has python3; then
    run python3 "$KEEL_HOME/scripts/plan_graph.py" --quiet
  fi
  # Forgotten debug prints.
  # The pattern is split ("AGENT""DBG") so this script does not match itself;
  # .md files and scripts/ are excluded so the pack's own docs are not flagged.
  DBG=$(grep -rn --exclude-dir={.git,node_modules,logs,.venv,scripts,tests} \
        --exclude="*.md" "AGENT""DBG|" . 2>/dev/null | head -5)
  if [[ -n "$DBG" ]]; then
    echo "  ! temporary debug prints still present — remove before closing the task"
    echo "$DBG" | sed 's/^/    /'
    FAIL=1
  fi
fi

# ──────────────────────────────── UNIT TESTS ────────────────────────────────
if [[ "$MODE" == "unit" || "$MODE" == "all" ]]; then
  step "Unit tests"
  if [[ $PY -eq 1 ]] && has pytest; then
    run pytest -q -x --tb=short -m "not integration"
  fi
  if [[ $JS -eq 1 ]] && has npx; then
    if grep -q '"vitest"' package.json 2>/dev/null; then
      run npx --no-install vitest run --reporter=dot
    elif grep -q '"jest"' package.json 2>/dev/null; then
      run npx --no-install jest --silent
    fi
  fi
fi

# ───────────────────────────── INTEGRATION TESTS ────────────────────────────
if [[ "$MODE" == "integration" || "$MODE" == "all" ]]; then
  step "Integration tests"
  if [[ $PY -eq 1 ]] && has pytest; then
    run pytest -q --tb=short -m integration || true   # no marked tests = not an error
  fi
fi

if [[ "$MODE" == "quality" ]]; then
  step "Final artifacts"
  run python3 "$KEEL_HOME/scripts/quality.py" --verify -- "$@"
elif [[ "$MODE" == "all" ]]; then
  step "Formatted outputs"
  if [[ $PY -eq 0 && $JS -eq 0 ]]; then
    run python3 "$KEEL_HOME/scripts/quality.py" --discover
  else
    run python3 "$KEEL_HOME/scripts/quality.py" --auto
  fi
fi

# ──────────────────────────────────── RESULT ───────────────────────────────────
if [[ $FAIL -eq 0 ]]; then
  RESULT="VERIFY: PASS"
else
  RESULT="VERIFY: FAIL"
fi
echo "$RESULT ($(date +%H:%M:%S), mode=$MODE)" | tee logs/agent/last_verify.txt
exit $FAIL
