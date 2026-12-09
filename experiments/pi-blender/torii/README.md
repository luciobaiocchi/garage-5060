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

## Extend the take into spring

The spring version keeps the accepted five-waypoint route and adds two seconds of travel along its final tangent. The supervisor added a flowering tree on the right bank and a displaced water surface with moving ripples. The scene and motion guide use 161 frames at 608 × 352 and 16 fps. The first shot remains reproducible with the original commands above.

Use the same Blender binary, sd-cli build, Wan VACE v3 checkpoint, text encoder and Wan 2.1 VAE as for the original. Set the five executable and weight paths first, then run from this directory.

```bash
export GRTX_BLENDER SD_CLI VACE_GGUF UMT5_GGUF WAN21_VAE
spring=$(mktemp -d)
./render-spring.sh "$spring"
```

The script first audits the path and clearance. It pairs the [Krea appearance reference](spring-reference.png) with 33 evenly spaced depth frames and checks the short preview using the [Garage review tool](../README.md#review-a-local-preview). The published edit restores the ten-second staging timeline and interpolates four frames between each pair of generated frames with FFmpeg motion compensation. A second check covers the finished edit. For a full 161-frame native Wan pass, supply `native` as the second argument to both shell scripts. The native take showed a straight bright band on the water near the far bank. In the selected edit the reflections read more clearly. Interpolation can soften the boat’s silhouette at the post. Set `GRTX_LOOK_REFERENCE` to try a different look. A fresh directory preserves the previous take.

For comparisons between video models, replay the same shot with its original positive and negative prompts. The spring crossing uses [spring-look.json](spring-look.json). Record any differences in guide frames, depth controls and sampler settings alongside the clips.

Krea 2 Turbo generated the reference locally at 960 × 576 with the eight-step Euler recipe, CFG 1, Q4_K_M weights and seed 5062. Its image was scaled and centre-cropped to 608 × 352. The included reference is the exact input to Wan.

The script saves the Blender scene, initial still, geometry and appearance audits, depth sequence and silent film. To encode a synchronized 720p split-screen, render the colour guide from the saved scene and run the FFmpeg export. The tested host had Fontconfig and Liberation fonts installed.

```bash
mkdir -p "$spring/color"
"$GRTX_BLENDER" -b "$spring/torii.blend" -t 3 --python-exit-code 1 \
    --python-expr 'import bpy; bpy.context.scene.cycles.samples=3; bpy.context.scene.cycles.use_denoising=False' \
    -o "$spring/color/frame_####" -F PNG -a
./share-spring.sh "$spring"
```
