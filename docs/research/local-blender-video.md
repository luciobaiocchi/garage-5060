# A local video studio for Garage 5060

Research proposal · 8 December 2026 · RTX 5060 Ti 16 GB, Ryzen 5 3600, 16 GB system RAM

**Install Blender on the workstation. Use Qwen to edit a shot through small, typed operations. Try Wan 2.1 VACE 1.3B first for camera-controlled video and keep Wan 2.2 TI2V-5B as the measured image-to-video baseline.** The current Garage diffusion runtime already documents VACE control frames at the revision used by the lab. A new GPU software stack is optional. [Pinned Wan runtime documentation](https://github.com/leejet/stable-diffusion.cpp/blob/682da3a5331d58b9b2a42e5374cfef77227441b7/docs/models/wan.md) · [Proposed setup, tools and trials](local-blender-video-plan.md)

## What to take from Higgsfield

Cinema Studio separates decisions about the film from decisions about a shot. The director can reuse a location or subject, specify focal length and motion per shot, and carry settings forward with a reference image. Its developers describe tuning the appearance of lens choices with cinematographers. A saved focal length in Blender provides an actual perspective projection. Recreating a named lens's flare, distortion or bokeh would be a separate optical or compositing task. Higgsfield publishes a product design we can study. Its article supplies no Garage hardware measurements or evidence for a dependency on Blender. [Engineering account](https://higgsfield.ai/blog/how-we-built-cinema-studio) · [Cinema Studio guide](https://higgsfield.ai/creator-hub/help-center/tools/how-do-i-use-cinema-studio)

For Garage, keep the shot as an editable file. A user asking for a slower dolly should be able to open the two scene versions, read the camera displacement in metres, and play them against the same sound. A versioned shot description, stable asset IDs, and a record of the chosen take would provide most of that user experience. Generation and review can then run with local weights.

## Existing work worth reproducing

| Project | What the source demonstrates | Decision for Garage |
| --- | --- | --- |
| Blender in background mode | A script can load a scene, update it through Blender Python, save a new version and render without driving the UI. | Use the official Linux build and a pinned LTS patch. Keep the GUI available to the artist. [Blender CLI](https://docs.blender.org/manual/it/4.5/advanced/command_line/arguments.html) |
| MCP for Blender | An existing agent-to-editor bridge exposes scene operations. | Useful reference for an interactive editor. GRTX can dispatch a handful of local Python functions directly. A transport protocol alone does not improve the planner's choice of tools. [MCP for Blender](https://github.com/ahujasid/mcp-for-blender) |
| ComfyUI-Blender | Artists export a working ComfyUI graph in API format and expose selected inputs through an add-on. The author lists add-on v3.3.4 for Blender 4.5. | Useful later for artist-authored graphs. Pin Blender, add-on and graph versions together if adopted. A local ComfyUI worker can also accept a validated graph at its loopback API. [Add-on and compatibility](https://github.com/alexisrolland/ComfyUI-Blender) · [Queue and history API](https://docs.comfy.org/development/comfyui-server/comms_routes) |
| blender-wan-6gb | An animated Blender camera drives a geometry depth sequence. The pipeline feeds this to VACE in ComfyUI and saves the grey preview, settings and output. It supports depth reuse, overlapping windows and optional frame interpolation. | Closest reproducible reference. Borrow its depth-only test and side-by-side preview. Its native output is 16 fps. Interpolated 24 fps increases playback smoothness without adding generated frames to the benchmark. [Pinned workflow and results](https://github.com/arasarkan/blender-wan-6gb/tree/b9474829297f81677589228d6ad30ccd71d3ce5a) |
| NVIDIA GenAI Creator Toolkit | A Blender blockout and style reference guide a local video workflow. NVIDIA documents a Linux configuration with 32 GB VRAM for the featured workflows. | Useful reference for authoring the guides. Its hardware envelope exceeds this workstation's. [NVIDIA workflow overview](https://developer.nvidia.com/blog/how-to-build-run-and-scale-high-quality-creator-workflows-in-comfyui/) |

## Video models by task

| Task | Model and runtime to try | Evidence and limitations |
| --- | --- | --- |
| Animate a still | **Wan 2.2 TI2V-5B Q5_K_M** in the existing stable-diffusion.cpp build | Already completed on Garage. A good baseline for Krea art and free motion. The existing recipe conditions the first frame; later camera motion can drift. [Garage recipe](../video.md) · [Model card](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B) |
| Follow a Blender camera and moving geometry | **Wan 2.1 VACE 1.3B** at 480p. First test the documented GGUF Q8_0 control-video path. The FP16 ComfyUI workflow provides a second implementation for diagnosing problems. | The pinned CLI takes a directory of frames. Start with zero-padded PNGs and a fixed depth range. Use a matching **Wan 2.1 VAE**. Verify the encoder, model and VAE hashes before reusing local components. Generated shapes and surface detail can still drift. [Pinned CLI examples](https://github.com/leejet/stable-diffusion.cpp/blob/682da3a5331d58b9b2a42e5374cfef77227441b7/docs/models/wan.md) · [VACE model](https://huggingface.co/Wan-AI/Wan2.1-VACE-1.3B) |
| Fast visual drafts | **LTX-Video 2B 0.9.8 distilled**, using the upstream distilled configuration | Lightricks positions it for low-memory, fast iterations. Time a first-frame-conditioned draft locally before adding another weight set. Its role would be trying compositions. Depth adherence needs a separate compatible control path. [Upstream configurations](https://github.com/Lightricks/LTX-Video) |
| Joint sound and picture, or a more demanding control experiment | **LTX-2.3 distilled 22B** with the matching Union Control IC-LoRA for depth, edges or pose | Candidate if RAM measurements permit. A 5060 Ti-specific community setup specifies 64 GB host RAM and reports 36–40 GB in use. That exact workflow exceeds our 16 GB RAM. The limit belongs to the workflow. A shorter or differently quantized pipeline needs its own evidence. [Model card](https://huggingface.co/Lightricks/LTX-2.3) · [Control nodes](https://github.com/Lightricks/ComfyUI-LTXVideo) · [5060 Ti owner's hardware and caveats](https://huggingface.co/Smite79/LTX-2.3-RTX5060Ti) |

## What has actually been timed

| Source | Hardware and workload | Reported measurement |
| --- | --- | --- |
| Garage, woodblock koi | 5060 Ti 16 GB, 16 GB RAM. Krea keyframe and Wan 5B Q5_K_M at 640 × 384, 161 native frames, 16 fps, 20 steps. | 259 s total through first MP4 encode, including 208.7 s for the Wan stage. Peak sampled whole-card memory during Wan was 13.32 GiB. Final surface treatment and water mix followed. Our underwater clip used a different resolution and two segments. [Garage measurements](../video.md) |
| Hakattekara | 5060 Ti 16 GB, 32 GB RAM. Wan 5B, 704 × 1280, 121 frames, 24 fps, 20 steps, 17 clips at this resolution. | Median 547.8 s for generation. Image preparation and editing were outside the timing. Useful evidence for the cost of higher resolution. [Owner's measurements](https://hakattekara.com/articles/rtx5060ti-16gb-what-you-can-do/) |
| blender-wan-6gb author | 4050 Laptop 6 GB, 32 GB RAM. VACE 1.3B FP16, 832 × 480, 81 frames, 20 steps. | 14.6 minutes, reported peak 4.7 GB VRAM. The author's 10-second figure is an estimate. This run establishes a working control path on consumer hardware. Garage still needs a timed trial with half the host RAM. [Performance table](https://github.com/arasarkan/blender-wan-6gb/tree/b9474829297f81677589228d6ad30ccd71d3ce5a#performance-rtx-4050-laptop-6-gb-832480-20-steps) |

The figures cover different resolutions, frame counts, machines and timing boundaries. Use them to pick experiments. Only a matched run on Garage can establish speed, peak memory and usable takes per hour for this project.

## Visual review and sound

A text-only planner can check camera transforms and read validation errors. It needs a visual model or an artist to judge whether refraction or a shadow makes a submerged fish look airborne. A candidate is Qwen3-VL-4B-Instruct as a separate local reviewer of three frames or a contact sheet. It needs a vision-capable runtime and its matching visual components. The text encoder packaged with the Garage Krea recipe does not establish a working reviewer. Test the reviewer on deliberately flawed and clean clips and score agreement with the artist. [Vision model card](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct) · [Krea recipe](../image-smoke.md)

Use the existing seeded water track for the koi. For narrated scenes, Kokoro or Pocket TTS can generate a separate voice track on the CPU. Preserve the WAV hash for picture-only edits and mux it at the end. Synchronized speech requires checking the mouth motion and timing separately. [Garage voice measurements](../speech.md) · [Existing sound mix](../video.md#add-the-water-sounds)

## Independent review

A second research agent reviewed the two documents and checked the pinned VACE control-video example, the community benchmark hardware and the memory requirement of the LTX workflow. Its main correction concerned the trial design. Comparing 5B first-frame conditioning with 1.3B VACE changes two variables. The trial plan now includes a matched VACE comparison with static and animated depth. It also distinguishes camera travel over a fixed duration from stretching a shot to preserve the endpoint. Validation on the Garage workstation remains future work.
