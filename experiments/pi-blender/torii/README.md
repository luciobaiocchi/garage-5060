# A paper boat through a torii

One continuous move at 16 fps. The paper boat passes behind the left post, crosses the gate plane and turns towards the lens. Pi asks a local text-only Qwen for the five positions in the river plane. Blender supplies the gate, boat mesh, slight camera drift and interpolation. The renderer measures the proposed move before any GPU video generation.

## Replay the selected move

Use Blender 4.5.17 LTS and the stable-diffusion.cpp build and Wan 2.1 VACE v3 weights from the [pilot recipe](../README.md). Run from this directory. The checked-in waypoints include one supervisor correction to the skill-assisted proposal.

```bash
shot=$(mktemp -d)
"$GRTX_BLENDER" -b -t 4 --python-exit-code 1 -P shot.py -- render selected.json "$shot"
./render.sh "$SD_CLI" "$VACE_GGUF" "$UMT5_GGUF" "$WAN21_VAE" "$shot/depth" "$shot/torii.mp4"
```

The Blender command writes a scene, initial colour still, 129 depth images and a geometry audit. Only the depth sequence and text prompts condition this Wan take. The colour rendering in the comparison shows the planned action in a more readable form.

To evaluate a new route, point Pi's local staging extension at a fresh output file with `GRTX_BOAT_PLAN`. Load `plan.ts`, expose only `stage_boat`, and use the contents of `brief.txt`. Add the pinned Scenario blockout skill for the skill-assisted condition. Use the same endpoint, geometry tool and brief for the plain condition. Run `shot.py -- check` with the resulting waypoint file and an output directory to score it without rendering. See the [Pi and public skill setup](../README.md).

The ray test samples eight points on the boat and counts how many are hidden by the left post or its base from the animated camera. A clearance warning means the conservative circular bound on the hull overlaps the circular bound on either post. It flags a possible collision. The crossing test checks when the centre moves through the gate plane between the posts. These measurements apply to Blender geometry.
