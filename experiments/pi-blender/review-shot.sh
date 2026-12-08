#!/usr/bin/env bash
# Run with the local Qwen endpoint and GRTX_PI configuration from the pilot.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo "Usage: $0 PREVIEW.mp4 LOOK_REFERENCE.png" >&2
    exit 2
fi
export GRTX_PILOT_DIR
GRTX_PILOT_DIR=$(cd "$(dirname "$0")" && pwd)
export GRTX_PILOT_TAKE GRTX_LOOK_REFERENCE
GRTX_PILOT_TAKE=$(realpath -e "$1")
GRTX_LOOK_REFERENCE=$(realpath -e "$2")
"${GRTX_PI:?}" --agent-dir "${GRTX_PI_CONFIG:?}" --model garage/garage-qwen --thinking off \
    --offline --no-session --no-extensions --no-mcp --no-skills --no-builtin-tools --no-context-files \
    --skill "$GRTX_PILOT_DIR/skills/local-shot-review/SKILL.md" -e "$GRTX_PILOT_DIR/review-preview.ts" \
    --tools review_preview --system-prompt 'Review the bound local shot. Use the review_preview tool to read the evidence before reporting.' \
    -p '/skill:local-shot-review Review this take against the supplied look. In at most 60 words report the status, flag names and sampled times. Mention one property that needs visual inspection. Use the fractions as fractions of all pixels.'
