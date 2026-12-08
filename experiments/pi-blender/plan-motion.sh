#!/usr/bin/env bash
# Stage a read-only analysis on a bound scene via the local Pi/Qwen endpoint.
set -euo pipefail
if [[ $# != 3 ]]; then
    echo "Usage: $0 SCENE.blend OUTPUT_DIRECTORY 'DIRECTOR BRIEF'" >&2
    exit 2
fi
export GRTX_PILOT_DIR GRTX_MOTION_SCENE GRTX_MOTION_RUNS
GRTX_PILOT_DIR=$(cd "$(dirname "$0")" && pwd)
GRTX_MOTION_SCENE=$(realpath -e "$1")
mkdir -p "$2"
GRTX_MOTION_RUNS=$(realpath -e "$2")
"${GRTX_PI:?}" --agent-dir "${GRTX_PI_CONFIG:?}" --model garage/garage-qwen --thinking off \
  --offline --no-session --no-extensions --no-mcp --no-skills --no-builtin-tools --no-context-files \
  --skill "$GRTX_PILOT_DIR/skills/local-shot-review/SKILL.md" -e "$GRTX_PILOT_DIR/motion-tools.ts" \
  --tools inspect_motion_scene,plan_motion_samples \
  --system-prompt 'Read the bound scene with inspect_motion_scene. Use plan_motion_samples once for the named subjects and obstacles. Report measured windows and artifact paths.' \
  -p "/skill:local-shot-review $3"
