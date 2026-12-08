#!/usr/bin/env bash
# Run after the planner has released the GPU.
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
for ((frame=0; frame<=128; frame++)); do
    printf -v filename 'frame_%04d.png' "$frame"
    test -s "$depth/$filename"
done

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
prompt='A single continuous cinematic shot of a small ivory folded paper boat drifting on a jade stream in a quiet Japanese garden. One vermilion wooden torii gate stands in shallow water, with dark stone feet and a curved black lintel. The same small cream origami boat enters from the left behind the left post, emerges between the posts and curves toward the lens. Close-up of unmistakable angular folded paper riding low on the water, a delicate V-shaped wake trails behind. Weathered wood, smooth river stones, distant forest, soft overcast daylight. Slow movement, stable camera, tactile detail.'
negative='cuts, titles, people, duplicate boats, yacht, mast, sailboat, floating in midair, deformed gate, fast camera pan'

"$runtime" -M vid_gen --diffusion-model "$model" --t5xxl "$encoder" --vae "$vae" \
    --control-video "$depth" --video-frames 129 --fps 16 -W 640 -H 384 \
    --temporal-tiling --steps 16 --cfg-scale 6 --sampling-method euler --flow-shift 8 \
    -s 5061 -p "$prompt" -n "$negative" -o "$work/take.avi"
ffmpeg -nostdin -loglevel error -i "$work/take.avi" -an -c:v libx264 -crf 18 \
    -pix_fmt yuv420p -movflags +faststart "$output"
