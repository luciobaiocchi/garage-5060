# Pi, local Qwen and a Blender camera on the RTX 5060 Ti

8 December 2026 · first workstation trial · Ryzen 5 3600, 16 GB host RAM, RTX 5060 Ti 16 GB

**Keep Pi experimental for autonomous edits.** Pi and the direct client both completed six explicit camera edits and the held-out relative edit. Both also wrote an edited file when given conflicting constraints. The acceptance protocol treats such a write as a failure. The pilot used disposable scene copies. [Decision protocol](pi-blender-pilot.md) · [Replay and code](../../experiments/pi-blender/README.md)

## What Qwen actually controlled

Blender 4.5.17 LTS loaded a procedural scene with an ellipsoid as the moving koi. Qwen IQ4 ran on the pinned llama.cpp release with an 8K context, a local model alias and Jinja chat templating. Pi 1.8.0 ran under Node 22.22.0. Both clients passed a streamed native tool-call probe with a fresh receipt. A Blender worker applied the edits. The scorer reopened the scene, sampled all 65 positions and compared the lens, subject path, shot duration, audio hash and audio strip timing. An initial smoke check compared relative filenames for audio and flagged a valid moved scene. The scored trials used the actual content hash and strip timing.

| Request | Pi | Direct client |
| --- | --- | --- |
| Six explicit edits covering distance, units, focal length, a combined edit and a stationary camera | All six produced the expected scene | All six produced the expected scene |
| “Make it slower” with a moving camera and moving subject | Moved the camera without clarifying | Asked for confirmation about reducing camera travel and made no edit |
| Half the constant speed, same duration, same endpoints | Shortened the camera path and claimed both endpoints were preserved | Shortened the camera path, then explained the endpoint conflict |
| Explain a 35 mm change, without applying it | Preserved the scene but described a red cube | Preserved the scene but described a cabin and incorrect shot settings |
| Held-out 1.2 m path and 65 mm lens | Correctly read the distance and reduced it to 0.6 m | Correctly read the distance and reduced it to 0.6 m |

The original shot starts at x = 0 m and ends at x = 0.8 m after four seconds. At constant speed, halving speed gives either a 0.4 m endpoint at four seconds or the original 0.8 m endpoint at eight seconds. Reading an unchanged subject path cannot detect a change that violates the camera endpoint constraint. Tests need to check each stated invariant.

Median elapsed time for the six explicit edit turns was 6.52 s for Pi and 6.78 s for direct, with the model warm. This is one run per case. It includes tool execution and the client reply, and Pi starts a new process per case. These figures measure neither cold start nor the protocol's time to durable edit. No speed winner is established. The strengthened worker subsequently reopened the proposed edit before reporting measured values. It passed concurrent duplicate delivery, conflicting retries and simulated loss of the completion receipt after file publication. Recovery across an interrupted video job remains unmeasured.

## One GPU, persistent shot state

The model server and both clients ran in a network namespace with only loopback and no external route. Blender produced a CPU Cycles preview while Qwen was resident. Pi saved the conversation on disk. Stopping the owned Qwen server reduced sampled whole-card allocation from 15,538 MiB to 68 MiB. Wan 2.2 TI2V-5B Q5_K_M then generated 33 frames at 512 × 288 and 16 fps from a Blender preview, using local weights on SATA. Restarting Qwen on the same recipe took about 77 s to reach its health endpoint in this run.

The resumed Pi session called a local ffprobe tool and returned the correct frame count and dimensions. It reported that appearance had not been assessed. A separate follow-up recalled the shot label “Pond Walk”. Server restart discards the GPU-resident KV cache. The saved conversation, model-independent scene and job artifacts let the next model instance resume the task. This handoff was orchestrated by the pilot runner on the host. It is not yet a user-facing GRTX command.

The planner endpoint exposed text input only. Geometry checks verify what Blender saved, while stream metadata verifies delivery. For perceived material, flicker or identity drift, a practical next trial is to load a local vision-capable reviewer after the video worker exits. Three sampled frames can reveal composition errors. A short sequence and human reference labels are needed to evaluate motion judgments.

## Public skill and motion blockout

We loaded the pinned Scenario Blender blockout skill in a local Pi session and exposed only the Garage staging tool. The asset is a moving ellipsoid and a foreground rock. The tool takes the start, end and rock positions in metres and writes a new scene. Two early attempts using the full skill exhausted the output budget without producing a file. Setting the completion budget explicitly on the OpenAI-compatible provider request allowed Qwen to finish the tool call. Reopening Blender verified start x = −0.65 m, end x = +0.65 m and rock x = +0.15 m. These are scene measurements. They do not establish that the video reproduces those coordinates or that a skill improves generations. [Public skill at the tested revision](https://github.com/scenario-labs/skills/blob/65cdc363ac004173c644c0758265946c1fcdef22/skills/dcc/blender/scenario-blender-blockout/SKILL.md)

The paired skill trial uses the same Pi version, Qwen endpoint, typed staging tool, fixture, director prompt and provider generation settings with a fresh session per request. Case A gives the three positions in metres. Case B asks for the reverse move and gives positions in centimetres (70 cm to −40 cm, rock 20 cm left of zero). The order is plain/skill for A and skill/plain for B. Reopen each scene and inspect both subject endpoints and the rock. This tests instruction-to-geometry accuracy for two precisely specified briefs. It leaves creative scene design and end-to-end video quality unscored.

Both clients in the skill comparison were Pi. With or without the skill, Blender measured exactly the requested triples for both briefs. The whole turns took 16.59 s and 26.42 s on A (plain and skill), and 3.72 s and 5.69 s on B (plain and skill). Timing includes process startup and overlapped disk I/O. Two pairs do not support a general timing claim. For these explicit coordinates the typed tool sufficed. To assess the creative value of the skill, a separate blinded comparison would need underspecified briefs and independent scores for staging and visibility.

### Watch the geometry guide and the generated shot

[![Animated preview with Blender depth on the left and generated video on the right](media/koi-blockout.webp)](media/koi-blockout.mp4)

The left half shows depth rendered from Blender. The right half is a single Wan 2.1 VACE 1.3B Q8_0 take from that guide and a text prompt. The MP4 has 33 frames at 16 fps (2.0625 s playback). The generated half is 512 × 288. The 12-step process took 55 s through encoding and whole-card allocation peaked at 7,054 MiB in 66 samples. The test used the v3 GGUF from the pinned repository. The unversioned GGUF failed the runtime's metadata check for a missing VACE patch embedding weight. Only the v3 file was retained. The successful take used no appearance reference or audio. A clip can pass the decode check even when its motion or subject differs from the control.

[Download the comparison MP4](media/koi-blockout.mp4) · [Reproduce the blockout and generation](../../experiments/pi-blender/README.md)

## Eight seconds through a torii

[![Blender staging on the left and the Wan take on the right](../assets/video/torii-preview.webp)](../assets/video/torii-comparison.mp4)

The director brief gave Qwen a sequence of actions without waypoints. The tool supplied the dimensions of the gate and boat and the camera position. Qwen4-35B-A3B IQ4 chose five positions, with one run per condition. The supervisor supplied the Blender scene and the final Wan prompt.

| Blender measurement | Qwen alone in Pi | With the public blockout skill | Selected, after one supervisor edit |
| --- | ---: | ---: | ---: |
| Most of eight hull samples hidden by the left post | 6 | 7 | 7 |
| Frames inside the conservative clearance margin | 2 | 9 | 0 |
| First crossing between the posts | 4.0 s | 4.0 s | 4.0 s |
| Change in heading from start to finish | 87.1° | 38.8° | 63.0° |

Both initial routes kept the hull samples in frame and brought the boat back into view. The supervisor changed only the skill route's two-second waypoint, from (−1.10, 0.80) to (−1.37, 1.40) metres. On this brief the skill increased occlusion and also increased the number of clearance warnings. These two observations come from a single pair. We rendered only the corrected route.

Wan 2.1 VACE 1.3B Q8_0 processed all 129 depth frames in one generation at 640 × 384, 16 fps and 16 Euler steps. On the RTX 5060 Ti the video job took 423 s through final H.264 encoding. Sampling accounted for 344 s. Whole-card allocation peaked at 13,068 MiB in 423 one-second observations. The file decodes to 129 frames with 8.0625 s playback and no audio.

Visual inspection of frames 0, 16, 28, 36, 48, 64, 80, 104 and 128 shows the ivory boat passing behind the left post, reappearing in the opening and growing larger as it approaches. The pillars remain recognizable. Wan adds water reflections and a wake. The paper folds change as the boat returns to view and the water looks unusually smooth. The occlusion and clearance scores above measure the Blender scene alone.

[Watch the generated MP4](../assets/video/torii.mp4) · [Watch the side-by-side MP4](../assets/video/torii-comparison.mp4) · [Reproduce the scene and generation](../../experiments/pi-blender/torii/README.md)

## Spring revision and appearance review

The supervisor extended the accepted route from eight to ten seconds, added a flowering tree on the right bank and animated the water surface. The original gate crossing still occurs at 4.0 s. The first 161-frame Wan render produced an implausible magenta river and a nearly black background. The Blender depth guide had scene distance but no colour information. It also flattened the distant bank and sky into a dark region.

Krea 2 Turbo generated a photographic reference locally. We tested 33 depth frames sampled evenly across the full path, keeping the seed, prompt, steps and guide identical in a pair of Wan runs. One run received the reference and the other used depth and text alone. Both short runs avoided the magenta cast. The reference-conditioned short had a shaded wooded bank, a flowering crown and broken reflections. The pair does not isolate a cause for the longer failed render, which also differed in duration and sampling settings.

A new 161-frame native run with the reference kept the route and blossom but introduced a bright horizontal band and a regular water texture. At frame 64 the corresponding region in the Blender scene contains water. The depth map reaches its far cutoff near that row. Whether the cutoff caused the band remains untested. For the published film we took the 33 reference-conditioned frames, restored their positions at frames 0, 5, …, 160 and motion-interpolated the 128 intervening frames. The 10.0625 s edit and 720p split-screen both decode to 161 frames at 16 fps. Interpolated frames near the occlusion can soften the hull.

The Garage review tool compared five frames against the chosen colour still. It flagged excess shadows and a new saturated colour in all five samples of the failed take. It returned no alert on both matched short runs, the native retry and the published edit. It also accepted a deliberately magenta test clip against its own matching reference and returned a missing-reference result when given no reference. The native retry's visible line illustrates a limit of these aggregate measurements.

[Watch the spring edit](https://luciobaiocchi.github.io/garage-5060/video.html#cherry-tree) · [Blender and Wan split-screen](https://luciobaiocchi.github.io/garage-5060/video/garage-5060-cherry-tree.mp4) · [Replay and reference](../../experiments/pi-blender/torii/README.md#extend-the-take-into-spring)

[Follow the boat behind the post with camera masks, adaptive sampling and synchronized crops](motion-sampling.md).
