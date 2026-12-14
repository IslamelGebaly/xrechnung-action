#!/usr/bin/env bash
# Runs the Action's two steps outside GitHub, the way the composite action wires them.
# Usage: test/run-local.sh "glob pattern(s), one per line" [fail-on] [language]
# Prints the step outputs, the job summary and the exit code.
set -uo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
export GITHUB_ACTION_PATH="$here"
export GITHUB_WORKSPACE="${GITHUB_WORKSPACE:-$(pwd)}"
export RUNNER_TEMP="$work/tmp"; mkdir -p "$RUNNER_TEMP"
export RUNNER_TOOL_CACHE="${RUNNER_TOOL_CACHE:-$HOME/.cache/rechnungpasst-local-toolcache}"

export GITHUB_OUTPUT="$work/setup-output"; : > "$GITHUB_OUTPUT"
bash "$here/src/setup.sh" || { echo "setup failed"; exit 3; }
get() { grep "^$1=" "$work/setup-output" | tail -n1 | cut -d= -f2-; }
if [ "$(get java-found)" != "true" ]; then echo "No Java 11+ found (the Action would install it)"; exit 3; fi

export GITHUB_OUTPUT="$work/check-output"; : > "$GITHUB_OUTPUT"
export GITHUB_STEP_SUMMARY="$work/summary.md"; : > "$GITHUB_STEP_SUMMARY"
export INPUT_FILES="$1" INPUT_FAIL_ON="${2:-error}" INPUT_LANGUAGE="${3:-de}"
export INPUT_FAIL_ON_UNSUPPORTED="${INPUT_FAIL_ON_UNSUPPORTED:-true}" INPUT_REPORT_DIR=""
export RP_VALIDATOR_JAR="$(get validator-jar)" RP_CONFIG_DIR="$(get config-dir)"
export RP_VALIDATOR_VERSION="$(get validator-version)" RP_CONFIG_NAME="$(get config-name)"
python3 -I "$here/src/check.py"
code=$?
echo "----- outputs"; cat "$GITHUB_OUTPUT"
echo "----- summary"; cat "$GITHUB_STEP_SUMMARY"
echo "----- exit code: $code"
exit $code
