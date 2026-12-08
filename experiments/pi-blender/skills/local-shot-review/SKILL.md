---
name: local-shot-review
description: Check a local Blender-to-video shot before a long generation or promotion. Use for motion constraints, appearance drift, and comparing a guide with an encoded take.
---

Preserve the director’s brief separately from the acceptance checks. Identify an observable motion event, the required look, and what the director left open. Keep the approved scene and take while comparing revisions.

When the supervisor changes a shot in Blender, record the observed failure, the input that revealed it, the smallest repeatable operation and the check that would accept or reject the result. Put object identities, coordinates, artistic choices and thresholds for this shot in its recipe. Give the planner the operation as a parameterized tool or an existing tool call in the skill. Replay it on the original shot and on a different scene before claiming it transfers. Credit the supervisor and the model separately.

Use the staging tool that exposes the relevant controls. For a route through an obstacle, inspect the path from the animated camera at occlusion, reappearance and crossing. Read the Blender audit before spending GPU time. A clearance warning is a conservative bound. Make the smallest adjustment that resolves it and remeasure the scene.

For a scene with moving meshes, call `inspect_motion_scene` and choose the subject and relevant opaque obstacles from the returned names. Call `plan_motion_samples` with the renderer’s frame-count constraint, a sparse stride and a margin on either side of events. Read the timeline and the subject/obstacle masks. Check disappearance, first visible pixels on re-entry, surface intersections and changes of travel direction. Check the returned subject and obstacle lists against every requested participant, including passive contact targets. Use each obstacle’s own measured ranges when naming which object hid or contacted the subject. Retry an incomplete selection before reporting an absence of events. If exact names are known, bind them as required meshes. Report actor names and threshold choices. A cut, transparency, volume or shading effect may need a different guide.

Feed the selected depth frames in chronological order. Retain the original first and last frame, keep every frame in the measured event window, and interpolate only time gaps. Use the same prompt, weights, seed and appearance reference for a first comparison. A different sequence length changes the noise tensor and can change the entire take. Review its whole look as well as subject crops around the event.

If the subject goes soft after an event, review the approach and final pose as well as the crossing. Use `watch_event.py --frames FIRST LAST` with that interval and check the same projected subject across takes. Inspect consecutive original and interpolated positions against the sampling report. If the edge or internal folds are already soft at original positions, try clearer subject lighting or focus in a new take. Inspect the new take at the same timestamps before promoting it.

If the output looks grainy, inspect native model pixels before export, fixed-timeline anchors after interpolation, and the delivered encode at the same display size. Run a small matched interval before changing model size, weight precision or spatial resolution. Compare one variable at a time; save source frame numbers, precision, dimensions and codec alongside any quality claim.

For a new look, use a colour reference representative of the intended exposure and palette. Depth encodes distance. Render a short preview that spans the planned action with the intended weights, guidance and appearance reference. Call `review_preview` on the bound preview and colour reference. Investigate `review` flags at the reported times. If the reference is missing, record the missing evidence. Coloured lighting, night shots and intentional grade changes call for a reference that reflects that choice.

A `no_alert` result covers only the sampled colour and exposure measurements. Inspect synchronized frames for subject identity, motion, occlusion and material realism. If the available model accepts text only, report which properties were measured and leave visual judgments to the supervisor or a local vision-capable reviewer. Recheck the finished take because a longer run can drift after the preview window.

When investigating a cause, compare the same guide frames, seed, prompt, sampler and step count while changing one conditioning input. Report what that comparison supports. Keep successful recipes and representative media with the versioned scene and model settings.
