import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import register from "../motion-tools.ts";

const tools = {};
register({ registerTool(tool) { tools[tool.name] = tool; } });
const scene = (await tools.inspect_motion_scene.execute()).details;
assert.deepEqual(scene.meshes, ["Cart", "Column", "Stop"]);
process.env.GRTX_REQUIRED_MESHES = JSON.stringify(["Cart", "Column", "Stop"]);
await assert.rejects(tools.plan_motion_samples.execute("missing", {
  subjects: ["Cart"], obstacles: ["Column"], stride: 5, padding: 2, frame_multiple: 4,
}), /Required meshes omitted.*Stop/);
const result = (await tools.plan_motion_samples.execute("fixture", {
  subjects: ["Cart"], obstacles: ["Column", "Stop"], stride: 5, padding: 2, frame_multiple: 4, hidden_fraction: 0.02, turn_degrees: 25,
})).details;
const r = JSON.parse(readFileSync(result.report));
assert.equal(result.thresholds.hidden, 0.02);
assert.deepEqual(result.obstacles, ["Column", "Stop"]);
assert(r.samples[0].visible_pixels > 0 && r.samples[22].visible_pixels === 0);
assert(r.by_obstacle.Column.occlusion.some(([a,b]) => a <= 22 && b >= 22));
assert.deepEqual(r.by_obstacle.Column.mesh_intersection, []);
assert.deepEqual(r.by_obstacle.Stop.mesh_intersection, r.events.mesh_intersection);
assert.deepEqual(result.by_obstacle, r.by_obstacle);
assert(r.events.turn.some(([start, end]) => start <= 40 && end >= 40));
assert.equal((r.source_frames.length - 1) % 4, 0);
assert.equal(r.source_frames[0], 0);
assert.equal(r.source_frames.at(-1), 64);
for (const [start, end] of r.dense) {
  for (let frame = start; frame <= end; frame++) assert(r.source_frames.includes(frame));
}
console.log(JSON.stringify(result));
