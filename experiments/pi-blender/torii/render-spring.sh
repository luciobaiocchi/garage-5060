#!/usr/bin/env bash
# Use a fresh directory. All executable and model paths are local.
set -euo pipefail
out=${1:?Supply an output directory}
mode=${2:-edit}
case "$mode" in
    edit|native) ;;
    *) echo "Choose edit or native." >&2; exit 2 ;;
esac
src=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out/depth" "$out/probe-depth"
out=$(cd "$out" && pwd)
reference=${GRTX_LOOK_REFERENCE:-"$src/spring-reference.png"}
test -s "$reference"
"${GRTX_BLENDER:?}" -b -t 4 --python-exit-code 1 -P "$src/shot.py" -- spring-render "$src/selected.json" "$out"
python3 - "$out/audit.json" <<'PY'
import json
import sys
with open(sys.argv[1]) as file:
    audit = json.load(file)
if not (audit["in_frame"] and audit["reappears"] and audit["crossing_frames"]
        and audit["ends_toward_camera"] and audit["clearance_warnings"] == 0):
    sys.exit("Review the Blender path before running Wan.")
PY

prompt='Daylight photograph of a Japanese shrine in spring. Soft sky, a vermilion torii gate, a flowering cherry on the far right bank, moss and distant green woodland. Clear shallow water reveals small river pebbles beneath soft moving silvery reflections. A little ivory origami boat glides behind the left post, reappears between the gateposts, and approaches the camera with a delicate wake. Quiet natural light, realistic materials, slow continuous shot.'
negative='cuts, illustration, plastic toy, solid water, duplicate boat, titles'
generate() {
    local frames=$1 depth=$2 prefix=$3
    "${SD_CLI:?}" -M vid_gen --diffusion-model "${VACE_GGUF:?}" --t5xxl "${UMT5_GGUF:?}" --vae "${WAN21_VAE:?}" \
        --control-video "$depth" -i "$reference" --video-frames "$frames" --fps 16 -W 608 -H 352 \
        --temporal-tiling --steps 16 --cfg-scale 6 --sampling-method euler --flow-shift 8 \
        -s 5061 -p "$prompt" -n "$negative" -o "$prefix.avi"
    ffmpeg -nostdin -loglevel error -i "$prefix.avi" -an -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart "$prefix.mp4"
}

for ((frame=0; frame<=32; frame++)); do
    printf -v source_frame 'frame_%04d.png' "$((frame * 5))"
    printf -v probe_frame 'frame_%04d.png' "$frame"
    ln -s "$out/depth/$source_frame" "$out/probe-depth/$probe_frame"
done
generate 33 "$out/probe-depth" "$out/preview"
python3 "$src/../review_preview.py" "$out/preview.mp4" --reference "$reference" --gate | tee "$out/preview-review.json"
if [[ $mode == native ]]; then
    generate 161 "$out/depth" "$out/spring"
else
    # The 33 generated frames match guide indices 0, 5, ... 160 at 16 fps.
    ffmpeg -nostdin -loglevel error -i "$out/preview.mp4" \
        -vf 'settb=1/16,setpts=5*N,tpad=stop_mode=clone:stop_duration=1,minterpolate=fps=16:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1' \
        -frames:v 161 -an -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart "$out/spring.mp4"
fi
python3 "$src/../review_preview.py" "$out/spring.mp4" --reference "$reference" --gate | tee "$out/final-review.json"
