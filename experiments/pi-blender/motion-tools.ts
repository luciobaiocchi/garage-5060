import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync } from "node:fs";
import { join } from "node:path";

export default function motionTools(pi) {
  function measure(args, name) {
    const root = process.env.GRTX_MOTION_RUNS;
    mkdirSync(root, { recursive: true });
    const output = mkdtempSync(join(root, "scene-"));
    const worker = join(process.env.GRTX_PILOT_DIR, "motion", "analyze.py");
    execFileSync(process.env.GRTX_BLENDER, [
      "--disable-autoexec", "-b", process.env.GRTX_MOTION_SCENE, "-t", "2",
      "--python-exit-code", "1", "-P", worker, "--", "--out", output, ...args,
    ], { timeout: 300000 });
    return { output, data: JSON.parse(readFileSync(join(output, name), "utf8")) };
  }

  pi.registerTool({
    name: "inspect_motion_scene", label: "List scene meshes and camera",
    description: "Read the bound Blender scene before selecting subjects and obstacles by their exact names.",
    parameters: { type: "object", properties: {}, additionalProperties: false },
    async execute() {
      const { data } = measure(["--list"], "scene.json");
      return { content: [{ type: "text", text: JSON.stringify(data) }], details: data };
    },
  });
  pi.registerTool({
    name: "plan_motion_samples", label: "Measure visibility and plan frame density",
    description: "Measure selected meshes in the bound shot. Return event windows, the sampling plan and paths to the lossless visibility masks. Names must come from inspect_motion_scene.",
    parameters: { type: "object", properties: {
      subjects: { type: "array", minItems: 1, items: { type: "string" } },
      obstacles: { type: "array", items: { type: "string" } },
      stride: { type: "integer", minimum: 1 }, padding: { type: "integer", minimum: 0 },
      hidden_fraction: { type: "number", exclusiveMinimum: 0, maximum: 1, description: "Minimum fraction of the projected subject hidden by an obstacle. Default 0.02." },
      turn_degrees: { type: "number", exclusiveMinimum: 0, maximum: 180, description: "Minimum heading change over a half-second interval. Default 25 degrees." },
      frame_multiple: { type: "integer", minimum: 1 },
    }, required: ["subjects", "obstacles", "stride", "padding", "frame_multiple"], additionalProperties: false },
    async execute(_id, args) {
      const required = JSON.parse(process.env.GRTX_REQUIRED_MESHES || "[]");
      const selected = new Set([...args.subjects, ...args.obstacles]);
      const missing = required.filter(name => !selected.has(name));
      if (missing.length) {
        throw new Error(`Required meshes omitted: ${JSON.stringify(missing)}. Include them in the appropriate roles and retry.`);
      }
      const flags = [...args.subjects.flatMap(x => ["--subject", x]), ...args.obstacles.flatMap(x => ["--obstacle", x]),
        "--stride", String(args.stride), "--padding", String(args.padding), "--frame-multiple", String(args.frame_multiple)];
      if (args.hidden_fraction !== undefined) flags.push("--hidden", String(args.hidden_fraction));
      if (args.turn_degrees !== undefined) flags.push("--turn-degrees", String(args.turn_degrees));
      const { output, data } = measure(flags, "motion.json");
      const summary = { subjects: data.subjects, obstacles: data.obstacles, thresholds: data.thresholds, events: data.events, by_obstacle: data.by_obstacle, dense: data.dense, frames_to_generate: data.source_frames.length + data.tail_padding,
        report: join(output, "motion.json"), masks: join(output, "masks.mkv") };
      return { content: [{ type: "text", text: JSON.stringify(summary) }], details: summary };
    },
  });
}
