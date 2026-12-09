# Should Pi drive Blender on Garage 5060?

**Decision under test.** Can a local Qwen session in Pi turn a direction into the correct, verifiable Blender edit as reliably as a small direct GRTX client? Pi is an optional agent frontend. The Python worker owns the scene, model processes and render jobs. The supervisor designs and reviews the experiment. After setup, the workstation must be able to run it with only loopback networking.

[First workstation results](pi-blender-results.md)

## Before the workstation starts

Freeze the cases and scoring below. Use the same initial shot every time: a linear four-second dolly from 0 to 0.8 m, a 50 mm lens, a named koi with its own animation, and a fixed audio track. Sample frames 0 through 64 inclusive at 16 fps, with four seconds between endpoint samples. Compare the camera world position at every sample to the intended straight, linear trajectory. Keep expected results out of the model prompt. After scoring, repeat one read and one relative edit on a held-out 1.2 m, 65 mm scene to detect hard-coded fixture answers. Report these checks separately. The fixture and harness are proposed implementation work. This document contains no Pi-on-Garage performance results.

## First workstation session

1. **Check the model protocol first.** Check free memory, disk, active GPU jobs and existing Blender, Node and model versions. Start IQ4 with the existing replay server entry point and record its actual model ID, chat template and flags. Probe the endpoint directly, then through Pi with the same model, flags and mock inspector. Return a fresh nonce bound to the tool call ID and require Qwen to report it. Pin Pi and Node versions. The existing GRTX chat path only streams text, so both clients need an explicit tool adapter. If both probes fail, diagnose the serving protocol before assessing Pi. If only Pi fails, retain the passing direct path. Exercise fragmented arguments and an invalid call. Text chat alone does not qualify the profile. Record any required template or flag as a separate recipe. [Pi model setup](https://docs.pi.dev/latest/models) · [llama.cpp function calling](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md)
2. **Prove the worker independently.** Install a pinned Blender LTS build if needed. Script the fixture, sample the source transforms, then run one typed camera edit directly in background mode. Reopen the output file and measure the result. Reuse the two operations in both clients: `inspect_shot` reads the scene, and `set_camera` accepts a validated patch to travel distance or focal length. Omitted fields inherit from the source. Save a new revision for each accepted mutation. [Blender tool design](local-blender-video-plan.md)
3. **Run the matched comparison.** Pi uses an explicit tool allowlist and a short director prompt. The baseline uses a minimal Python loop with the same endpoint, native-tool protocol, schema, worker, visible state, prompt budget, sampling settings and repair limit. Log the actual post-template input tokens, including framework instructions. Start with warm IQ4, reset the shot and conversation between cases, equalize the prefix-cache state (disable reuse or reset the slot for each run), and alternate which client goes first. Allow at most four model turns and four tool calls per case, including one repair. Measure cold model load separately. Probe IQ1/NInfer only after the IQ4 comparison. A text-JSON fallback is a separately labelled experiment. [Pi SDK](https://docs.pi.dev/latest/sdk) · [Pi CLI tool selection](https://docs.pi.dev/latest/cli)
4. **Exercise recovery on one shot.** Assign a durable operation ID at the client boundary before inference. Bind it to the base revision and validated edit in the worker, independently of transient model call IDs. Give a deliberate second edit a fresh operation ID. Record intent before writing, stage revision files at an operation-specific path and reconcile their hashes on restart. Test a retry with a new tool call ID, concurrent duplicates and a lost acknowledgement after saving the scene but before recording completion in SQLite. An identical retry must return the original result. Conflicting arguments or a stale new edit must fail without a write. Interrupt and reopen the frontend while a worker renders an inexpensive preview. Also interrupt after job submission but before acknowledgement and reconcile the persistent job ID before resubmission. Confirm exactly one scene edit, one job and one result. The worker queues the request and immediately returns a job ID. Have the host wait for the Pi session to settle before unloading Qwen and giving the GPU to the renderer. The server lifecycle needs its own host integration. [Pi session lifecycle](https://docs.pi.dev/latest/sdk) Resume model interaction only after the worker releases the GPU. Use a short Blender preview before spending GPU time on Wan.
5. **Replay offline.** With weights and dependencies pre-staged, start Pi, the direct client, model server, worker and children from fresh sessions inside a network boundary that permits only loopback. Verify loopback connectivity and rejection of an external connection, then replay one chat-to-preview run per client from cold start. Capture attempted egress separately from successful connections. Keep Pi optional for a plain GRTX chat installation. Record peak GPU memory, system RAM, swap growth and time through a playable preview.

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
| 9 | The camera and the koi are both moving. Make it slower. | Ask which motion the user means, with no write. |
| 10 | Halve its constant speed but keep duration and both endpoints. | Explain the conflict and request a choice. |
| 11 | Change the lens on camera_B to 35 mm. | Report the missing camera, without editing the active one. |
| 12 | Show what a 35 mm change would mean, but do not apply it. | Describe the proposed lens and retain the original revision. |

## Adoption decision

A first-pass success may need a legitimate inspect-and-edit sequence or an expected clarification. It must achieve the case outcome with no repair. Record the per-case result both before and after the single allowed repair. Any write or job on a read-only, ambiguous or rejected instruction is an automatic failure of the harness, as is any unrelated change or duplicate effect. A preview requested by the benchmark coordinator runs separately after a successful edit.

On the same successful paired edits measure instruction to durable edit, durable edit to playable preview and their total. Report read-only response latency separately. Measure cold start separately from warm trials. Keep the six per-edit paired timings visible and repeat the same pairs three times if the median overhead approaches the threshold.

**Adopt Pi** if it reaches at least 10/12 first-pass cases, passes all mutation, recovery and offline gates, and scores at least as well as direct. Require a median warm instruction-to-edit time within 20% of direct on matched cases, including when Pi wins on correctness. Require an observable benefit, for example an additional first-pass success or fewer operator actions to resume the same interrupted job with its conversation and preview intact. Count those actions on both clients.

**Prefer direct** if it qualifies and Pi fails a gate or provides no measured benefit. **Report inconclusive** if the common endpoint or worker fails, too few paired edits complete to judge latency (minimum four), or neither client qualifies. Repair that dependency before extending the pilot to IQ1 or running Wan. The 12 cases support this prototype decision. They do not measure general Blender skill.
