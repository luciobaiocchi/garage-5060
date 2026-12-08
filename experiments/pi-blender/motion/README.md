# Camera-space motion sampling

The inputs are a saved Blender scene, its active camera, any moving mesh subjects and the opaque meshes that can hide or touch them. Pi can read the scene and choose objects by name. Its extension calls the same headless worker as the command below. The worker opens the scene read-only and writes its masks and measurements into a separate run directory.

```bash
./plan-motion.sh shot.blend runs/motion 'Measure the moving subject and its foreground obstacle. For Wan use frame multiple 4, stride 5 and padding 4.'
```

After the brief, optionally pass exact mesh names as separate shell arguments. The tool rejects selections that omit a required mesh and tells the planner which names to include. Use this when the brief already identifies participants, including any passive contact target. Each invocation gets its own directory. The launcher prints a receipt from the last completed Blender measurement, including all event windows and the number of frames planned. The model’s prose is saved separately in `planner.txt`.

Run the launcher from `experiments/pi-blender` after the [local Pi setup](../README.md). To run directly from this directory, choose exact mesh names in the scene. The example uses the previously staged spring shot.

```bash
"$GRTX_BLENDER" --disable-autoexec -b shot.blend --python-exit-code 1 \
    -P analyze.py -- --list --out runs/inventory
"$GRTX_BLENDER" --disable-autoexec -b shot.blend --python-exit-code 1 \
    -P analyze.py -- --subject 'Ivory origami boat' --obstacle 'Gate post' --obstacle 'Post foot' \
    --stride 5 --padding 4 --frame-multiple 4 --out runs/motion
```

Choose the smallest set of meshes relevant to the action. The mask movie is lossless. Red is visible subject, green is a camera-visible obstacle and blue marks the hidden subject projection. Cyan is the overlap of a visible obstacle and the hidden subject behind it. The visibility fraction divides hidden pixels by subject pixels in the projected image. Other scene geometry, transparency, motion blur, postprocessing and depth of field are outside this geometric check. The rasterizer supports opaque meshes in perspective and orthographic cameras, with full-frame rendering and triangles clear of the near clipping plane.

The report contains separate occlusion and surface intersection intervals for each obstacle. It measures each obstacle independently against the selected subjects, so two overlapping blockers can both be reported. The combined occlusion fraction counts each hidden subject pixel once. The report lists occlusion, entry or exit of the projected subject, intersections of evaluated mesh surfaces, and turns of the subject origins. Surface intersections can miss touching surfaces or a mesh entirely inside another. Turn detection compares travel directions over a quarter-second on each side of the current frame. The default occlusion threshold is 2% and the default turn threshold is 25 degrees. The director chooses the margins and thresholds for each shot. The plan includes every dense frame and the first and last shot frames, and adds sparse frames to satisfy the chosen model’s temporal constraint. If the entire timeline is already dense, the last frame can be repeated as model-only padding. Retiming discards that tail.

## From a plan to a film

Use a single fixed depth range for the shot. Supply an existing full-length numbered sequence beginning at the scene’s first frame, or use `depth.py` to render a range at the target resolution. Full guides retain source frame numbers. For a standalone probe, pass `--number-from-zero`. Use a fresh output directory for each run.

```bash
python3 timeline.py controls runs/motion/motion.json full-depth runs/ordered
python3 generate.py ../torii/spring-look.json runs/ordered reference.png runs/generated --size 608 352
python3 timeline.py retime runs/motion/motion.json runs/generated/decoded.mkv runs/candidate.mp4
```

Set `SD_CLI`, `VACE_GGUF`, `UMT5_GGUF` and `WAN21_VAE` to local paths. The example prompt and seed belong to the spring film. Replace the JSON and reference for a new subject. If the runtime exhausts GPU memory during VAE encoding, use `generate.py --vae-tile-size WIDTH HEIGHT` alongside the normal arguments. This divides the control frames into spatial tiles for VAE encode and decode. The lossless PNGs and FFV1 file let you inspect model pixels before delivery encoding. Retiming copies the decoded anchor images and fills missing intervals with FFmpeg motion interpolation, then encodes the final H.264 file. Dense windows contain no interpolated frames. To inspect one event, run `python3 watch_event.py runs/motion/motion.json previous.mp4 runs/candidate.mp4 runs/closeup.mp4`. The tool finds the padded event interval, derives a crop from the subject’s projected bounds and presents masks and both films in parallel at half speed. Both film inputs must match the measured cadence and shot length. Use `--event` and `--index` to select other events, or `--frames FIRST LAST` for an inclusive interval such as the approach after a crossing.

## Independent fixture

The orthographic cart crosses behind a column, turns and meets a stop. Its subject, obstacles, camera and trajectory differ from the film. With the pilot Node environment active:

```bash
export GRTX_PILOT_DIR="$(cd .. && pwd)"
export GRTX_MOTION_RUNS="$(mktemp -d)"
export GRTX_MOTION_SCENE="$GRTX_MOTION_RUNS/cart.blend"
"$GRTX_BLENDER" -b --disable-autoexec --python-exit-code 1 -P check_motion.py -- "$GRTX_MOTION_SCENE"
node check-tools.mjs
```

To measure encoding changes, run `python3 compare_anchors.py motion.json generated.mkv delivered.mp4` with NumPy, FFmpeg and ffprobe available. The tool matches each decoded model frame to its position in the delivered film, checks dimensions and frame counts, and measures mean absolute error and PSNR on 8-bit grayscale pixels. Use it only with two stages of the same take. It measures pixel differences, not artistic quality.
