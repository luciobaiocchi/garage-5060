# Local Pi and Blender pilot

Linux research harness for one RTX 5060 Ti 16 GB. It runs Qwen through a loopback llama.cpp endpoint, makes new Blender files in a disposable directory and compares them with the input fixture. The test koi is an ellipsoid. It deliberately keeps the geometry simple so that a camera or timing error is easy to measure. [Decision protocol](../../docs/research/pi-blender-pilot.md)

## Reproduce the camera trial

Use the [IQ4 8K runtime and weights](../../docs/qwen4-iq4.md). Append `--jinja --alias garage-qwen` to the documented server arguments. Keep port 18636. Prepare Blender 4.5.17 LTS and verify its archive against Blender's release checksums. The tested host used Node 22.22.0 and Pi 1.8.0. All model calls go to the workstation. [Blender release files](https://download.blender.org/release/Blender4.5/) · [Pi custom endpoints](https://docs.pi.dev/latest/models)

Run the following from this directory. Set `GRTX_BLENDER` to the absolute path of the Blender binary. Use an empty directory for each experiment.

```bash
export GRTX_BLENDER=/path/to/blender
pilot=$(mktemp -d)
npm install --prefix "$pilot/pi" @earendil-works/pi-coding-agent@1.8.0
export GRTX_PI="$pilot/pi/node_modules/.bin/pi"
export GRTX_PI_CONFIG="$pilot/config"
mkdir -p "$GRTX_PI_CONFIG"
cat > "$GRTX_PI_CONFIG/models.json" <<'JSON'
{"providers":{"garage":{"baseUrl":"http://127.0.0.1:18636/v1","api":"openai-completions","apiKey":"local","models":[{"id":"garage-qwen","input":["text"],"contextWindow":8192,"maxTokens":512}]}}}
JSON
echo '{"compaction":{"enabled":false},"retry":{"enabled":false}}' > "$GRTX_PI_CONFIG/settings.json"
python3 probe.py
python3 trials.py "$pilot/run"
python3 check-recovery.py "$pilot/run/base.blend"
```

The trial alternates client order. Cases 13 and 14 use a held-out scene. The geometry check reopens the saved file and reads 65 camera and subject positions, the focal length, shot duration and source audio hash and time range. Read the actual replies for the read-only cases. A true `scene_ok` on a read-only request only indicates that the expected scene was preserved. The logged latency covers the client turn including tool execution. Pi starts a new process per case. Detailed traces and scene revisions stay in the local trial directory.

## From a blockout to a video

A fixed scene can provide either a still for Wan 2.2 TI2V-5B or a sequence of geometry guides for Wan 2.1 VACE 1.3B. The latter preserves information about motion after the first frame. The proposed worker saves the scene and receipt before yielding the GPU. A local supervisor can terminate its owned model process, wait for the GPU allocation to clear, render the video and restart the planner. Persist the Pi session and open it again after restarting the endpoint. The optional `inspect-take.ts` tool reads an encoded file through ffprobe. It measures the video streams; judging the imagery requires an artist or a local vision-capable model.

```bash
"$GRTX_BLENDER" -b "$pilot/run/03-pi/edited.blend" -t 2 --python-exit-code 1 \
    -P depth.py -- "$pilot/depth"
./render-vace.sh /path/to/sd-cli /path/to/vace-q8.gguf /path/to/umt5-q4.gguf \
    /path/to/wan_2.1_vae.safetensors "$pilot/depth" "$pilot/take.mp4"
```

The depth guide uses the first 33 frames at 16 fps, a fixed near/far range, CPU Cycles and 512 × 288 pixels. The clip's endpoint samples are two seconds apart. The VACE weight file used for the pilot is `wan2.1-v3-vace-1.3b-q8_0.gguf`, SHA-256 `ac0dcf0f1dd271352be972ce4b425e994a061cc0c650410dcd8d9fdf7f4940dc`. Use the Wan 2.1 VAE for VACE and the Wan 2.2 VAE for TI2V. [Pinned VACE weights](https://huggingface.co/calcuis/wan-1.3b-gguf/tree/0652f175f44055eb60cca26dd7cd89c14abe22ce) · [Garage encoder and video recipes](../../docs/video.md)

For a skill-assisted blockout, Pi can explicitly load the public Scenario Blender blockout instructions. The pilot's `stage_blockout` tool takes three coordinates, animates an ellipsoid past a foreground rock and saves a fresh proposal. The geometry operations run in Blender on the CPU. Review the skill as a text dependency and cache the selected revision. Our local tool can execute the scene setup independently of Scenario's hosted workflows. [Pinned public skill](https://github.com/scenario-labs/skills/blob/65cdc363ac004173c644c0758265946c1fcdef22/skills/dcc/blender/scenario-blender-blockout/SKILL.md) · [Pi skills](https://docs.pi.dev/latest/skills)

To reproduce the skill-assisted pass with the same model endpoint still running, fetch the single Markdown skill into the disposable directory. This uses the local geometry extension. It does not install a cloud plugin. The external skill contains about 5,000 prompt tokens in this configuration. The tested adapter sets the completion budget explicitly on the provider request.

```bash
skill="$pilot/skills/scenario-blender-blockout/SKILL.md"
mkdir -p "$(dirname "$skill")"
curl -fsSL https://raw.githubusercontent.com/scenario-labs/skills/65cdc363ac004173c644c0758265946c1fcdef22/skills/dcc/blender/scenario-blender-blockout/SKILL.md -o "$skill"
echo "12c8f87cd41e9f6239faa43cdb44b9fbdde16e2e5facba44d768f80e10e0213d  $skill" | sha256sum -c -
export GRTX_PILOT_DIR="$PWD" GRTX_FIXTURE="$pilot/run/base.blend" GRTX_BLOCKOUT="$pilot/skill-shot.blend"
"$GRTX_PI" --agent-dir "$GRTX_PI_CONFIG" --model garage/garage-qwen --thinking off \
  --offline --no-session --no-extensions --no-mcp --no-skills --no-builtin-tools --no-context-files \
  --skill "$skill" -e "$PWD/blockout.ts" --tools stage_blockout \
  --system-prompt 'Local Blender blocking pass. Call stage_blockout immediately with the requested coordinates. The tool implements the primitive, camera, metric scale and animation setup. Only report its result.' \
  -p '/skill:scenario-blender-blockout Use stage_blockout now: a koi moves from x=-0.65 to x=0.65 metres and the rock is at x=0.15. The camera and template are ready.'
"$GRTX_BLENDER" -b "$GRTX_BLOCKOUT" -t 2 --python-exit-code 1 \
    -P depth.py -- "$pilot/skill-depth"
```

Use the resulting `skill-depth` directory as the control input to the VACE command above. The workstation pilot used a loopback-only network namespace for inference. Pi's `--offline` option alone controls startup networking.

## Review a local preview

The Garage `local-shot-review` skill works alongside the public Scenario blockout skill. Scenario describes how to stage a guide. The Garage extension exposes `review_preview` to Pi and measures a clip against a colour still chosen for that shot. With the local Qwen endpoint and Pi configuration above, run:

```bash
./review-shot.sh /path/to/preview.mp4 /path/to/look-reference.png
```

For an unattended renderer, run `python3 review_preview.py preview.mp4 --reference look.png --gate`. Exit 0 means no sampled palette or exposure alert. Exit 3 means the reference is missing or a sample warrants review. Decode errors also exit nonzero. The script compares five times across the clip, flags a 30-percentage-point change in dark-pixel coverage or growth of a saturated hue band, and returns the evidence as JSON. Use a matching colour reference for stylized work. Inspect shape, material, temporal continuity and compliance with the director’s action separately. These thresholds are working heuristics from the pilot.

For shots where movement matters, the [motion tools](motion/README.md) inventory the scene, measure subjects and obstacles in camera space, and plan where to generate every frame. [The crossing study](../../docs/research/motion-sampling.md) includes the synchronized mask and the two generated takes.
