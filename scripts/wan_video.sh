#!/usr/bin/env bash
# Replay the Garage 5060 woodblock koi image-to-video check.
set -euo pipefail

if [[ $# != 3 ]]; then
    echo "Usage: $0 WEIGHTS_DIR SD_CLI OUTPUT.mp4" >&2
    exit 2
fi
weights=$1
sd_cli=$2
output=$3
root=$(cd "$(dirname "$0")/.." && pwd)
first_frame=${GARAGE_WAN_FIRST_FRAME:-"$root/docs/assets/video/koi-input.png"}
mkdir -p "$(dirname "$output")"
work=$(mktemp -d "$(dirname "$output")/.wan-video.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT

preview=()
if [[ -n ${GARAGE_WAN_PREVIEW_DIR:-} ]]; then
    mkdir -p "$GARAGE_WAN_PREVIEW_DIR"
    preview=(--preview proj --preview-interval 2 --preview-path "$GARAGE_WAN_PREVIEW_DIR/wan-preview.avi")
fi

"$sd_cli" -M vid_gen "${preview[@]}" \
    --diffusion-model "$weights/Wan2.2-TI2V-5B-Q5_K_M.gguf" \
    --t5xxl "$weights/umt5-xxl-encoder-Q4_K_M.gguf" \
    --vae "$weights/wan2.2_vae.safetensors" -i "$first_frame" \
    -p "The vermilion koi begins to swim. Its whole body undulates in a gentle S curve and its tail sweeps side to side. The fish travels across the paper toward the open water in front of its nose, little ripples trailing its tail. Preserve the two-dimensional Japanese woodblock print, black reeds, cream paper and vermilion ink. The overhead camera and reeds hold perfectly still. One continuous shot." \
    -n "photograph, photorealistic water, 3D rendering, camera movement, frozen fish, several fish, scene cut, letters, watermark" \
    -W 640 -H 384 --video-frames 161 --fps 16 --temporal-tiling --steps 20 \
    --sampling-method euler --flow-shift 3 --cfg-scale 6 -s 5060 -o "$work/clip.avi"

ffmpeg -nostdin -loglevel error -i "$work/clip.avi" -an \
    -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$work/clip.mp4"
mv -- "$work/clip.mp4" "$output"
