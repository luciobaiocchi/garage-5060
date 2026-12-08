#!/usr/bin/env bash
# Replay the Garage 5060 mug-and-bottle image-to-video check.
set -euo pipefail

if [[ $# != 3 ]]; then
    echo "Usage: $0 WEIGHTS_DIR SD_CLI OUTPUT.mp4" >&2
    exit 2
fi
weights=$1
sd_cli=$2
output=$3
root=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$(dirname "$output")"
work=$(mktemp -d "$(dirname "$output")/.wan-video.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT

ffmpeg -nostdin -loglevel error -i "$root/docs/assets/images/krea/binding.webp" \
    -vf scale=512:512:flags=lanczos -frames:v 1 "$work/still.png"

"$sd_cli" -M vid_gen \
    --diffusion-model "$weights/Wan2.2-TI2V-5B-Q5_K_M.gguf" \
    --t5xxl "$weights/umt5-xxl-encoder-Q4_K_M.gguf" \
    --vae "$weights/wan2.2_vae.safetensors" -i "$work/still.png" \
    -p "A single continuous studio shot. The camera slowly pushes straight forward toward the red ceramic mug on the left and the blue glass bottle on the right. Both objects stay perfectly still, keep their original shape and color, and gradually appear larger. The light gray shelf and soft lighting stay steady." \
    -n "static camera, cut, flicker, duplicate objects, text, distorted shapes" \
    -W 512 -H 512 --video-frames 49 --fps 24 --steps 20 \
    --sampling-method euler --flow-shift 3 --cfg-scale 6 -s 5060 -o "$work/clip.avi"

ffmpeg -nostdin -loglevel error -i "$work/clip.avi" -an \
    -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$work/clip.mp4"
mv -- "$work/clip.mp4" "$output"
