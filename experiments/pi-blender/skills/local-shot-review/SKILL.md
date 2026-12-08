---
name: local-shot-review
description: Check a local Blender-to-video shot before a long generation or promotion. Use for motion constraints, appearance drift, and comparing a guide with an encoded take.
---

Preserve the director’s brief separately from the acceptance checks. Identify an observable motion event, the required look, and what the director left open. Keep the approved scene and take while comparing revisions.

Use the staging tool that exposes the relevant controls. For a route through an obstacle, inspect the path from the animated camera at occlusion, reappearance and crossing. Read the Blender audit before spending GPU time. A clearance warning is a conservative bound. Make the smallest adjustment that resolves it and remeasure the scene.

For a new look, use a colour reference representative of the intended exposure and palette. Depth encodes distance. Render a short preview that spans the planned action with the intended weights, guidance and appearance reference. Call `review_preview` on the bound preview and colour reference. Investigate `review` flags at the reported times. If the reference is missing, record the missing evidence. Coloured lighting, night shots and intentional grade changes call for a reference that reflects that choice.

A `no_alert` result covers only the sampled colour and exposure measurements. Inspect synchronized frames for subject identity, motion, occlusion and material realism. If the available model accepts text only, report which properties were measured and leave visual judgments to the supervisor or a local vision-capable reviewer. Recheck the finished take because a longer run can drift after the preview window.

When investigating a cause, compare the same guide frames, seed, prompt, sampler and step count while changing one conditioning input. Report what that comparison supports. Keep successful recipes and representative media with the versioned scene and model settings.
