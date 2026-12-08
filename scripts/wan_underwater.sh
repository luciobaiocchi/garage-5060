#!/usr/bin/env bash
# Replay the underwater shot and match the boundary frame between segments.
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
work=$(mktemp -d "$(dirname "$output")/.underwater.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT

segment() {
    local input=$1 prompt=$2 seed=$3 name=$4
    "$sd_cli" -M vid_gen \
        --diffusion-model "$weights/Wan2.2-TI2V-5B-Q5_K_M.gguf" \
        --t5xxl "$weights/umt5-xxl-encoder-Q4_K_M.gguf" --vae "$weights/wan2.2_vae.safetensors" \
        -i "$input" -p "$prompt" -n "illustration, drawing, paper, surface view, breaching, backward swimming, frozen fins, stiff fish, duplicate fish, melting body, changing markings, camera tracking, camera shake, text" \
        -W 832 -H 480 --video-frames 81 --fps 16 --temporal-tiling --steps 20 \
        --sampling-method euler --flow-shift 3 --cfg-scale 6 -s "$seed" -o "$work/$name.avi"
    ffmpeg -nostdin -loglevel error -i "$work/$name.avi" -an \
        -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$work/$name.mp4"
}

segment "$root/docs/assets/video/underwater-input.png" "Underwater documentary footage. The one koi swims steadily headfirst toward the right past the stones. Each small lateral stroke of its tail propels its body forward. Its head stays steady while the wave moves down its flexible body to the tail. The camera rests on the pond bed, fixed in place; the pebbles stay in place as the fish passes them. Clear green water separates the fish from the camera. Continuous natural motion." 5060 first
ffmpeg -nostdin -loglevel error -i "$work/first.mp4" -vf 'select=eq(n\,80)' -frames:v 1 "$work/match.png"
segment "$work/match.png" "Underwater documentary footage. Continue the existing motion at the same pace. The koi stays in frame and cruises past the camera, tail and pectoral fins beating gently. Each small lateral stroke of its tail propels its body forward. Its head stays steady while the wave moves down its flexible body to the tail. The camera rests on the pond bed, fixed in place; the pebbles stay in place as the fish passes them. Clear green water separates the fish from the camera. Continuous natural motion." 5068 second
ffmpeg -nostdin -loglevel error -i "$work/first.mp4" -i "$work/second.mp4" \
    -filter_complex '[1:v]trim=start_frame=1,setpts=PTS-STARTPTS[b];[0:v][b]concat=n=2:v=1:a=0[v]' \
    -map '[v]' -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$work/complete.mp4"
mv -- "$work/complete.mp4" "$output"
