#!/usr/bin/env bash
# Place the colour blockout and generated take on one timeline for the 720p export.
set -euo pipefail
out=${1:?Supply the render directory with color/frame_0000.png and spring.mp4}
case "${2:-edit}" in
    edit) frame_credit='33 generated frames + 128 interpolated' ;;
    native) frame_credit='161 generated frames' ;;
    *) echo "Choose edit or native." >&2; exit 2 ;;
esac
fonts=$(dirname "$(fc-match -f '%{file}' 'Liberation Sans')")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cat > "$work/share.filter" <<FILTER
[0:v][1:v]hstack,scale=1280:-2,pad=1280:720:0:184:color=0xf7f5eb,
drawtext=fontfile=$fonts/LiberationSerif-Italic.ttf:text='Under the cherry tree':fontcolor=0x202019:fontsize=68:x=34:y=30,
drawtext=fontfile=$fonts/LiberationSans-Bold.ttf:text='GARAGE 5060':fontcolor=0xa63e15:fontsize=27:x=w-tw-36:y=56,
drawbox=x=34:y=122:w=1212:h=2:color=0x9b998d:t=fill,
drawtext=fontfile=$fonts/LiberationSans-Bold.ttf:text='Blender  /  staging':fontcolor=0x202019:fontsize=30:x=34:y=139,
drawtext=fontfile=$fonts/LiberationSans-Bold.ttf:text='Wan 2.1 VACE  /  generation':fontcolor=0x202019:fontsize=30:x=664:y=139,
drawtext=fontfile=$fonts/LiberationSans-Regular.ttf:text='Qwen + Pi planned the original route. Blender and Krea guided Wan.':fontcolor=0x202019:fontsize=34:x=34:y=592,
drawtext=fontfile=$fonts/LiberationSans-Regular.ttf:text='RTX 5060 Ti 16 GB    ·    $frame_credit    ·    16 fps':fontcolor=0x57574f:fontsize=27:x=34:y=655,
setsar=1,format=yuv420p
FILTER
ffmpeg -nostdin -loglevel error -framerate 16 -i "$out/color/frame_%04d.png" -i "$out/spring.mp4" \
    -filter_complex_script "$work/share.filter" -an -c:v libx264 -preset slow -crf 17 \
    -maxrate 8M -bufsize 12M -movflags +faststart "$out/garage-5060-cherry-tree.mp4"
