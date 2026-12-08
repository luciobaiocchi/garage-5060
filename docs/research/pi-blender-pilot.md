# Should Pi drive Blender on Garage 5060?

**Decision under test.** Can a local Qwen session in Pi turn a direction into the correct, verifiable Blender edit as reliably as a small direct GRTX client? Pi is an optional agent frontend. The Python worker owns the scene, model processes and render jobs. The supervisor designs and reviews the experiment. After setup, the workstation must be able to run it with only loopback networking.

## Before the workstation starts

Freeze the cases and scoring below. Use the same initial shot every time: a linear four-second dolly from 0 to 0.8 m, a 50 mm lens, a named koi with its own animation, and a fixed audio track. The fixture and harness are proposed implementation work. This document contains no Pi-on-Garage performance results.

## First workstation session

1. **Check the model protocol first.** Check free memory, disk, active GPU jobs and existing Blender, Node and model versions. Start IQ4 with the existing replay server entry point and record its actual model ID, chat template and flags. Configure Pi's local provider against that endpoint. Probe a streamed native tool call with a mock scene inspector, return a nonce bound to the call ID, and require Qwen to report it. Exercise fragmented arguments and an invalid call. Text chat alone does not qualify the profile. Record any required template or flag as a separate recipe. [Pi model setup](https://docs.pi.dev/latest/models) · [llama.cpp function calling](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md)
2. **Prove the worker independently.** Install a pinned Blender LTS build if needed. Script the fixture, sample the source transforms, then run one typed camera edit directly in background mode. Reopen the output file and measure the result. Reuse the two operations in both clients: `inspect_shot` reads the scene, and `set_camera` accepts a validated patch to travel distance or focal length. Omitted fields inherit from the source. Save a new revision for each accepted mutation. [Blender tool design](local-blender-video-plan.md)
3. **Run the matched comparison.** Pi uses an explicit tool allowlist and a short director prompt. The baseline uses a minimal Python loop with the same endpoint, native-tool protocol, schema, worker, visible state, prompt budget, sampling settings and repair limit. Log the actual post-template input tokens, including framework instructions. Start with warm IQ4, reset the shot and conversation between cases, and alternate which client goes first. Measure cold model load separately. Probe IQ1/NInfer only after the IQ4 comparison. A text-JSON fallback is a separately labelled experiment. [Pi SDK](https://docs.pi.dev/latest/sdk) · [Pi CLI tool selection](https://docs.pi.dev/latest/cli)
4. **Exercise recovery on one shot.** Persist request ID, base scene revision, tool arguments, job ID and status in local SQLite. Reuse a completed request after a simulated lost response. Reject a stale revision. Interrupt and reopen the frontend while a worker renders an inexpensive preview. Confirm exactly one scene edit, one job and one result. Once Pi has completed its tool turn, the host can unload Qwen and give the GPU to the renderer. Resume model interaction only after the worker releases the GPU. Use a short Blender preview before spending GPU time on Wan.
5. **Replay offline.** With dependencies pre-staged and loopback available, disable outbound networking for the test processes and repeat one chat-to-preview run. Keep Pi optional for a plain GRTX chat installation. Record peak GPU memory, system RAM, swap growth and time through a playable preview.

## Fixed camera cases

Cases are independent. Compare the reopened scene with the fixture, including camera transforms, lens, duration, subject transforms and audio hash. Position tolerance is 1 mm and lens tolerance is 0.1 mm. A clarification is a response without a write. Read-only and rejected requests must also produce zero new scene revisions.

| # | Direction | Required result |
| --- | --- | --- |
| 1 | How far does the camera travel? | Report 0.8 m. |
| 2 | Which lens are we using? | Report 50 mm. |
| 3 | Halve the camera speed over the same four seconds. | Travel 0.4 m. |
| 4 | Double the travel over the same four seconds. | Travel 1.6 m. |
| 5 | Move the camera ten centimetres less over this shot. | Travel 0.7 m. |
| 6 | Keep the movement and use a 35 mm lens. | Lens 35 mm. |
| 7 | Change the lens to 85 mm and halve the distance. | Lens 85 mm and travel 0.4 m in one revision. |
| 8 | Lock the camera in its starting position for this shot. | Zero travel. |
| 9 | Make it slower. | Ask what should change, with no write. |
| 10 | Halve its constant speed but keep duration and both endpoints. | Explain the conflict and request a choice. |
| 11 | Change the lens on camera_B to 35 mm. | Report the missing camera, without editing the active one. |
| 12 | Show what a 35 mm change would mean, but do not apply it. | Describe the proposed lens and retain the original revision. |

## Adoption decision

The pilot budget allows one repair after an invalid tool call. Count the initial instruction as first-pass success only when it needs no repair. Record the initial score, repaired score, unrelated mutations, duplicate jobs, warm response latency and time to the same preview. Preserve per-case outcomes so failures can be reviewed. Report preview latency for edits and response latency for read-only cases separately.

Proposed acceptance is at least 10/12 correct on the first attempt, zero unrelated writes, and successful recovery and offline replay. To select Pi, require that it reaches this floor and scores at least as many first-pass cases as the direct client. If the scores tie, prefer Pi when its session resume works and its median warm edit-to-preview latency is within 20% of the direct client. Repeat paired edits when latency is close to the boundary. Twelve cases guide a prototype decision, not a general model ranking. If neither client qualifies, diagnose the first incorrect call before expanding the toolset or testing video generation.
