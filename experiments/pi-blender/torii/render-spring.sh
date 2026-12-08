#!/usr/bin/env bash
# Use a new output directory. SD_CLI, VACE_GGUF, UMT5_GGUF and WAN21_VAE are paths to local files.
set -euo pipefail
out=${1:?Supply an output directory}
src=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out/depth"
"${GRTX_BLENDER:?}" -b -t 4 --python-exit-code 1 -P "$src/shot.py" -- spring-render "$src/selected.json" "$out"
test -s "$out/depth/frame_0160.png"
prompt='Naturalistic live action film of a small ivory origami paper boat on a shallow clear stream at a Japanese shrine in spring. A single flowering cherry tree grows on the far right bank, with a gnarled trunk, spreading branches of pale pink blossom, and a wooded slope receding into soft haze. A weathered vermilion torii stands in the stream. The camera looks slightly down at the current. Through the uneven translucent water you can see submerged brown pebbles, shifting caustics and broken rippling reflections of the gate and cherry branches. One cream paper boat glides behind the left post, reappears between the posts and approaches the lens, parting the current with a fine V-shaped wake. Unbroken natural motion, soft neutral daylight, muted natural colours, documentary cinematography.'
negative='CGI, render, videogame, miniature plastic toy, illustration, smooth pond, opaque solid green water, glossy mirror surface, artificial hedges, spherical bushes, plastic blossoms, oversaturated magenta, floating above water, giant boat, second boat, extra gate, titles, edits'
"${SD_CLI:?}" -M vid_gen --diffusion-model "${VACE_GGUF:?}" --t5xxl "${UMT5_GGUF:?}" --vae "${WAN21_VAE:?}" \
    --control-video "$out/depth" --video-frames 161 --fps 16 -W 608 -H 352 \
    --temporal-tiling --steps 18 --cfg-scale 6 --sampling-method euler --flow-shift 8 \
    -s 5062 -p "$prompt" -n "$negative" -o "$out/spring.avi"
ffmpeg -nostdin -loglevel error -i "$out/spring.avi" -an -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart "$out/spring.mp4"
