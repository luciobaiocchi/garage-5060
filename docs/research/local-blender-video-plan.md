# A Blender toolset a local model can use

Implementation proposal for the RTX 5060 Ti. The tool names below are draft interfaces. The existing GRTX command is `grtx run chat`. [Research and model shortlist](local-blender-video.md) · [Pi and direct GRTX pilot](pi-blender-pilot.md)

## Who does what

During development the supervisor designs the tool contracts, compares test outcomes and proposes revisions to the recipes. The workstation must be able to replay a saved brief with its network disconnected after downloading the weights. Running the film should require only local Qwen, local renderers and the runner. An unattended run uses deterministic checks and, if validated, a local visual reviewer. A human picks the creative take. This keeps the external development supervisor out of the media inference path.

## Workstation layout

1. Install a pinned official Linux Blender LTS build alongside FFmpeg. Use Blender 4.5 LTS for the first compatibility trial. Load a versioned template with an animated koi, a water plane, gravel and a camera. Run Blender headlessly for jobs and open the same project in the GUI to inspect the result. Prove a one-frame render under the workstation account before installing any add-on. [Blender CLI](https://docs.blender.org/manual/it/4.5/advanced/command_line/arguments.html)
2. Keep GRTX lightweight. A local Python worker owns shot JSON, the scene template and its edits. Launch Blender with a known script through its bundled Python. Exchange small JSON files and output paths with GRTX. Record source asset IDs and revisions. Use a project directory on NVMe for active frames and scratch. Keep archived weights or accepted takes on SATA and measure cold load separately when they live there.
3. Reuse the current Qwen profiles and stable-diffusion.cpp executable. Schedule one GPU owner per heavy phase. Let Qwen prepare a complete shot edit, release it, run Blender, then release Blender before loading video weights. CPU audio can run alongside GPU work once its effect on memory and render latency is measured. With 16 GB of host RAM, moving weights to CPU needs monitoring for swap and stalls. [Garage GPU measurements](../video.md) · [Qwen IQ4 setup](../qwen4-iq4.md)
4. Begin video control with the pinned CLI's VACE V2V example. Pre-stage the model, matching encoder and VAE, record file hashes, then try a directory of numbered control frames. If fidelity is poor, reproduce the community FP16 ComfyUI graph as a diagnostic with the same depth and seed. ComfyUI would live in its own environment, speaking only to loopback with a fixed graph and local model files. A separate GPU driver or toolkit update is not a prerequisite established by this research. [Pinned CLI](https://github.com/leejet/stable-diffusion.cpp/blob/682da3a5331d58b9b2a42e5374cfef77227441b7/docs/models/wan.md) · [ComfyUI reference](https://github.com/arasarkan/blender-wan-6gb)

## The interface for Qwen

Start with six operations. The dispatcher supplies the active project, valid IDs, units, defaults and recipe names. The model sees only the operations relevant to its current step. Internally each operation can perform many Blender or FFmpeg calls.

| Proposed call | What the worker does | Short response to Qwen |
| --- | --- | --- |
| `inspect_shot(shot)` | Read editable scene state, available assets, frame rate and duration. | Revision ID, subject, camera move, focal length, duration, available edits. |
| `set_camera(shot, move, travel_m, lens_mm)` | Apply an approved camera rig preset and generate its keys over the shot duration. | New revision, start/end transforms, actual travel and peak speed. |
| `set_subject_motion(shot, subject, path, depth_m)` | Bind a known asset to a preset path. Enforce scene units and water clearance. | New revision, minimum surface clearance and first failing frame if any. |
| `preview_shot(shot)` | Render three low-resolution RGB frames, a contact sheet and a cheap full movement preview. Check framing and clearance over the whole scene timeline. | Artifact IDs, flagged frames and violated constraints. |
| `render_take(shot, recipe, seed)` | Resolve a pinned recipe, render any required conditioning, submit the video job, assemble the audio, and return a job ID. | Job ID, then take ID, duration, measured time and peak memory. |
| `compare_takes(before, after)` | Compare manifests and produce synchronized playback of the two takes plus a short list of changed parameters. | Differences, checks, preview IDs and any unresolved quality question. |

For “halve the camera speed over the same four seconds,” expose the current travel distance before asking the model for its edit. If the original dolly travels 0.8 m at constant speed, the correct call moves it 0.4 m. If the user also wants to reach the original endpoint, the runner should ask whether to extend the shot to eight seconds. These are different edits.

```json
{"tool":"set_camera","args":{"shot":"pond_01","move":"dolly_in","travel_m":0.4,"lens_mm":50}}
```

Internally, dispatch against a schema with enums and numeric bounds. Reject an unknown object with a list of the valid IDs. Write each successful edit to a new scene revision. Associate calls with the input revision and request ID so that retrying after a timeout returns the existing result. The worker polls render jobs against their saved revision and forwards completion to the planner. A status check never regenerates the take. Store plain paths and the node graph in the worker. Give Qwen a compact state summary, one worked example and a short error it can correct once.

Test Qwen IQ4/llama.cpp and IQ1/NInfer on the same small set of requests. Choose by correct edits per minute including model load and retries. The existing 32K token rates measure text generation. Tool selection and parameter accuracy need separate tests. llama.cpp documents constrained JSON output for supported schemas. Probe the pinned executable first. For a runtime without that feature, validate a plain JSON reply at the dispatcher and allow one repair. [Grammar support](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md) · [Garage chat benchmarks](../../README.md#verified-single-user-profiles-at-32k)

## Rendering the guide

Keep metric depth or camera-space Z as a reference and export the normalized guide expected by the chosen model. Fix near and far for the entire take, record the polarity, and preview the first, middle and last maps. Exclude the refractive water plane from the geometry guide so the fish and gravel remain visible to the model. Render the water and lighting in a separate beauty pass. Save a silhouette or object-ID pass for measurement. A depth map constrains layout and occlusions but supplies little information about scales, pigment, reflection or refraction. Give the artist a side-by-side of the scene preview and generated take. [Community depth shader](https://github.com/arasarkan/blender-wan-6gb/blob/b9474829297f81677589228d6ad30ccd71d3ce5a/blender/render_depth.py) · [Blender render passes](https://docs.blender.org/manual/en/latest/render/layers/passes.html)

Keep video iterations cheap by approving motion in Blender first. Reuse guide frames when only the surface treatment changes. Invalidate them when camera, scene geometry, timing or the depth mapping changes. Start with a short native clip. Only try overlapping temporal windows after a single window succeeds. Measure the overlap penalty and inspect seams. Interpolate or upscale after selecting a take, recording native and delivered frame counts separately.

## Proposed acceptance trials

| Trial | Inputs | Decision |
| --- | --- | --- |
| Can Qwen drive the tools? | Twelve fixed instructions spanning camera, subject, preview and revision. Include ambiguous duration and a missing asset. Repeat with both Qwen profiles. | Score exact intent, correct arguments and irrelevant edits. Proposed target is 10/12 correct on the first attempt and zero unrelated changes. Record retries and elapsed time. |
| Can the workstation execute a shot offline? | Pinned local assets, engines and preloaded weights. Restart the runner with outbound access disabled, execute a saved brief, include CPU sound and export a playable MP4. | Verify audio/video streams, duration, expected frame count and completed job journal. A model download during replay is a failed trial. |
| Does Blender steer the generated camera? | Lock the brief, appearance reference where supported, seed per engine, output size and 16 fps. Render a fixed camera and a sideways dolly. Compare the Blender preview, Wan 5B first-frame baseline and VACE depth-guided outputs. Start with 33 frames, promote to 81. | Mark three background landmarks at the start, middle and end. Compare direction, displacement and occlusion order against Blender. Record normalized screen-position error and review side by side. Report this as a product comparison across different models and inputs. |
| Can the director make one precise revision? | Four-second shot, constant-speed 0.8 m dolly, immutable koi animation and audio. Request half the camera speed for the same duration. | Check 0.4 m travel in the scene, identical per-frame subject world transforms and source WAV hash. Judge the resulting clips separately for motion jitter, identity drift and apparent buoyancy. |
| Does a visual reviewer help? | Mix accepted takes with known faults including a fish crossing the surface, framing loss, flicker and a clean take. Give a local VLM frames, then a short native sequence. | Compare its labels with a blind human review, including false alarms. Use the sequence for temporal faults. Select the model only if it improves successful revisions per hour. |

**Isolate the value of animated depth.** Repeat the camera test within VACE using one native-resolution grey depth frame repeated over the clip, then the correct sequence of changing depth frames. Fix the model, quantization, encoder, VAE, reference image, sampler, steps, prompt, frame count and seed for each pair. A sideways dolly makes background parallax visible even if the fish swims in the opposite direction. Use two seeds. Preselect three background landmarks that should remain in view. For each landmark compare the generated 2D displacement from start to midpoint and end against the Blender preview, divided by the image diagonal. Count a missing landmark as an error of one diagonal. A proposed promotion threshold is correct direction on all three visible landmarks, no missing landmarks and median displacement error below 0.05 on both seeds. Report the static-guide score even if it matches or beats the animated guide.

The upstream CLI shows a Q8_0 UMT5 encoder, a Wan 2.1 VAE and CPU offload in its 33-frame example. Check the actual binary, matched dimensions, frame order and first/last frame coverage before timing. A padded final frame can look like motion failure. Compare offload settings only after one configuration completes and record host swap along with peak VRAM. Decode tiling is worth testing if VAE memory is the limiting phase. [Pinned control-video example](https://github.com/leejet/stable-diffusion.cpp/blob/682da3a5331d58b9b2a42e5374cfef77227441b7/docs/models/wan.md)

For each promoted preset, retain the scene and inputs, exact model and runtime revisions, seed, sampler, steps, control strength, VAE settings, native resolution and audio provenance. Measure setup/load, planning, Blender, control encoding, sampling, VAE decode and export separately where the runtime exposes them. Record per-phase GPU and host-memory peaks, swap growth, wall time and seconds per native output frame. Publish winning recipes and a short limitations note. Keep exploratory traces local and temporary.

The first milestone is a replayable Blender scene and a camera edit that passes the geometry checks. The second is a local VACE take that follows the revised camera under the workstation's memory budget. A polished ten-second demo follows once the five-second native take passes motion and appearance review.
