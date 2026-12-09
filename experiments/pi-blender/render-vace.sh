#!/usr/bin/env bash
# Run after the planner exits. The 33 depth frames describe seconds 0–2 at 16 fps.
set -euo pipefail

if [[ $# != 6 ]]; then
    echo "Usage: $0 SD_CLI DIFFUSION_GGUF UMT5_GGUF WAN21_VAE DEPTH_DIR OUTPUT.mp4" >&2
    exit 2
fi
runtime=$1
model=$2
encoder=$3
vae=$4
depth=$5
output=$6
for index in $(seq -w 0 32); do
    test -s "$depth/frame_00$index.png"
done
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
"$runtime" -M vid_gen --diffusion-model "$model" --t5xxl "$encoder" --vae "$vae" \
    --control-video "$depth" --video-frames 33 --fps 16 -W 512 -H 288 \
    --steps 12 --cfg-scale 6 --sampling-method euler --flow-shift 8 -s 5060 \
    -p "${GRTX_VIDEO_PROMPT-Underwater documentary shot of one white and vermilion koi swimming over a muted gravel bed, with three stones in the foreground. Calm daylight, subtle caustic light, gentle lateral camera movement.}" \
    -n "${GRTX_VIDEO_NEGATIVE-cuts, titles, duplicate fish, midair, deformed fins}" -o "$work/take.avi"
ffmpeg -nostdin -loglevel error -i "$work/take.avi" -an -c:v libx264 -pix_fmt yuv420p -movflags +faststart "$output"
