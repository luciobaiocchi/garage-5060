# What happens behind the gatepost?

[Watch the crossing at half speed](../assets/video/motion-closeup.mp4) · [Watch both complete 608 × 352 takes](media/motion-sampling.mp4)

The original spring film has a visible seam where a paper boat reappears from behind a wooden post. We used the original Blender camera and scene to answer two questions. When is the boat actually hidden? What happens if Wan generates every frame of that passage?

![Blender camera masks sampled across the boat’s passage behind the gatepost](media/motion-masks.png)

Blender measured the boat behind the left post and its foot. With an occlusion threshold of 2%, the event runs from frame 11 through 45. At frame 32, two seconds into the shot, 99.1% of the projected hull is hidden. The boat and post surfaces do not intersect in this measurement. In the half-speed clip, red marks the visible boat and cyan marks its hidden projection on the visible obstacle. The masks measure the guide geometry. Wan received depth and the original appearance reference.

| Same 161-frame timeline at 16 fps | Original uniform take | Event-guided take |
| --- | ---: | ---: |
| Generated frames | 33 | 69 |
| Interpolated frames | 128 | 92 |
| Sampling in the padded event, frames 7–49 | Every fifth frame | Every frame |

Both takes use the same Wan 2.1 VACE 1.3B Q8_0 weights, spring prompt, Krea reference, seed 5061 and 16 Euler steps. The new take has a more angular bow as it clears the post. It also picks up stronger glare that makes the ivory paper harder to see. Changing the number of latent frames changes the generated image throughout the take. The synchronized crops let you judge the tradeoff.

## How to repeat this on a different shot

The supervisor invoked Blender directly for the boat measurements and Wan render. The analysis is also exposed to the local planner through two Pi tools. Give it a saved scene, a brief, and optionally the exact names of required participants. The skill asks it to inventory the scene, measure the named subjects and obstacles, generate every frame around detected events, then inspect the reappearance against the original. The crop and event interval are computed from the scene.

We tested a different orthographic scene in which a cart travels behind a column, reverses direction and meets a stop. The first local Qwen run omitted the stop and reported no intersection for its selected objects. The tool now rejects a selection that omits an explicitly required mesh. With both obstacles selected it finds a turn at frames 38–42 and surface intersections at 54–57 and 59–63. With a per-obstacle measurement, local Qwen correctly attributed frames 16–28 to the column and 35–58 to the stop. Its prose still omitted one dense window and described the 53 planned frames as generated. The launcher now prints the Blender receipt directly. It includes both windows (14–30 and 33–64) and explicitly labels the frame count as planned. Geometry checks apply to selected opaque meshes viewed by the active camera. Smoke, glass and cuts need other controls.

[Run the motion tools](../../experiments/pi-blender/motion/README.md) · [Read the review skill](../../experiments/pi-blender/skills/local-shot-review/SKILL.md) · [Original film and staging](pi-blender-results.md#spring-revision-and-appearance-review)

## Where the grain appears

We compared the same 33 generated frames in the old MJPEG intermediate with their exact positions in the published H.264 edit. The mean absolute grayscale difference was 2.79 on a 0–255 scale (36.29 dB PSNR). The repeated bright water texture is visible in the earliest available intermediate and in lossless model output from a separate short run. Delivery encoding changes pixels, but the river already has this appearance upstream. These measurements cover the published file before any social platform recompression.

The 832 × 480 Q8 full take decoded to 161 frames at 16 fps. Sampling the 69 model frames took 313 s. The first VAE decode attempt exceeded available memory, then the runtime completed decoding with spatial and temporal tiling in 59 s. Compared with the decoded PNG sequence, the delivered film has a mean absolute difference of 2.04 grayscale levels at the 69 generated positions. In this take the hull clears the post, but its folds soften and the wake takes on two bright parallel lines near the end. We kept the original as the gallery film.

## Does more weight precision help?

[Watch all three probes on one clock](../assets/video/motion-precision.mp4)

The same 33-frame crossing was generated on one RTX 5060 Ti 16 GB. The timer covers the runtime's sampling phase. Decode and export take additional time. Both 480p probes used the runtime's spatial and temporal VAE tiling fallback.

| Diffusion weights | Native pixels | Sampling, 16 Euler steps | Model weight allocation reported by runtime |
| --- | --- | ---: | ---: |
| Q8_0 | 608 × 352 | 59.51 s | 2,260 MiB |
| Q8_0 | 832 × 480 | 125.84 s | 2,260 MiB |
| FP16 | 832 × 480 | 133.67 s | 4,112 MiB |

At 480p the foreground pebbles separate more clearly, while the river still looks stippled and the background takes on a different exposure. The two 480p clips have nearly the same boat silhouette, reflective hot spot and tree. The FP16 version also adds parallel step-like edges across the water under the gate. On this seed, spending almost twice the diffusion weight memory bought no visible improvement in water realism. The allocations above exclude the text encoder, VAE and work buffers.

For this shot we would keep Q8_0 and audition a different water and lighting reference, then compare a larger depth-conditioned model on the same short crossing. Wan lists 480p for VACE-1.3B and both 480p and 720p for VACE-14B. We have no 14B measurement on this card in this study. [Wan VACE model card](https://huggingface.co/Wan-AI/Wan2.1-VACE-14B#run-vace)

## Replay the full event-guided film

Start in `experiments/pi-blender/motion` with `SPRING_BLEND` pointing to the saved spring scene and the local [generator environment](../../experiments/pi-blender/motion/README.md#from-a-plan-to-a-film) set. The example uses Q8_0 and a fresh output directory for each stage.

```bash
"$GRTX_BLENDER" --disable-autoexec -b "$SPRING_BLEND" --python-exit-code 1 \
    -P analyze.py -- --subject 'Ivory origami boat' --obstacle 'Gate post' --obstacle 'Post foot' \
    --stride 5 --padding 4 --frame-multiple 4 --out measured
"$GRTX_BLENDER" --disable-autoexec -b "$SPRING_BLEND" --python-exit-code 1 \
    -P depth.py -- event-depth --plan measured/motion.json --number-from-zero --size 832 480 --depth 3 13
python3 generate.py ../torii/spring-look.json event-depth ../torii/spring-reference.png event-wan --size 832 480
python3 timeline.py retime measured/motion.json event-wan/decoded.mkv event-film.mp4
```

## Replay the precision and resolution comparison

Build the spring scene and set the runtime, text encoder and VAE paths as described in the [original recipe](../../experiments/pi-blender/torii/README.md#extend-the-take-into-spring). From `experiments/pi-blender/motion`, render 33 consecutive guides spanning the peak occlusion, then run each probe in its own output directory. Frame 0 of each probe corresponds to frame 16 of the film. Depth is mapped over the same 3–13 m range at both resolutions.

```bash
for size in 352 480; do
    width=608
    if [ "$size" = 480 ]; then width=832; fi
    "$GRTX_BLENDER" --disable-autoexec -b "$SPRING_BLEND" --python-exit-code 1 \
        -P depth.py -- "depth-$size" --range 16 48 --number-from-zero --size "$width" "$size" --depth 3 13
    VACE_GGUF="$VACE_Q8" python3 generate.py ../torii/spring-look.json "depth-$size" \
        ../torii/spring-reference.png "q8-$size" --size "$width" "$size"
done
VACE_GGUF="$VACE_FP16" python3 generate.py ../torii/spring-look.json depth-480 \
    ../torii/spring-reference.png fp16-480 --size 832 480
```

Set `VACE_Q8` and `VACE_FP16` to the local diffusion weights. The generator accepts either format. Keep the UMT5 Q4_K_M encoder, Wan 2.1 VAE, appearance reference, sampler and seed fixed. The two 480p probes use the exact same guide PNGs. The 352p comparison changes both the spatial grid and slightly the aspect ratio. Only the video diffusion weights change between the two 480p runs, using different checkpoint packages. [Q8_0 v3 GGUF](https://huggingface.co/calcuis/wan-1.3b-gguf/tree/0652f175f44055eb60cca26dd7cd89c14abe22ce) · [FP16 safetensors](https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/blob/d6258323e18f14c60d37899da97ca555f3118259/split_files/diffusion_models/wan2.1_vace_1.3B_fp16.safetensors)

## Keep the paper legible after the crossing

The first adaptive 480p edit generates every frame around the post and every fifth frame for most of the approach. At frames 80, 120 and 160 the folds are already soft in the generated PNGs. None of those three positions uses motion interpolation. To inspect an interval after the event, run `watch_event.py measured/motion.json earlier.mp4 candidate.mp4 review.mp4 --frames 63 120` from the motion directory.

The new trial measures the same scene with stride 2, four frames of event padding and the same 4k+1 constraint. It generates 105 frames and interpolates 56. This gives it every frame in the original event window and at least every second frame on the approach. The revised prompt describes deep focus, diffuse side light, distinct shaded folds and a fast shutter. The Krea reference, diffusion weights, seed, sampler, steps and native 832 × 480 resolution match the earlier 480p take. Changing both the prompt and the schedule tests a complete edit. It does not isolate a cause.

Follow the full-film commands above in a fresh directory, changing `--stride 5` to `--stride 2` and replacing the generate command with:

```bash
python3 generate.py ../torii/approach-look.json event-depth ../torii/spring-reference.png event-wan \
    --size 832 480 --vae-tile-size 416 240
```

The first attempt exhausted GPU memory during VAE encoding. The 416 × 240 spatial tiles let the encoder process the longer controls on the same 16 GB card.

On the 5060 Ti the runtime sampled the 105 frames in 569.75 s and decoded them in 75.01 s. The crease and the outline of the hull remain clear on the approach, but the bank and gate become very dark. We retained this trial as a playable experiment. For the featured sound edition we chose the earlier 608 × 352 native take, with 161 generated frames and no interpolated positions. Its folds are visible against a better-lit background, although a horizontal highlight remains across the water. [Watch the focus trial](https://luciobaiocchi.github.io/garage-5060/video/spring-focus-study.mp4) · [Watch the selected film and read the sound notes](https://luciobaiocchi.github.io/garage-5060/video.html#sound-and-focus)
