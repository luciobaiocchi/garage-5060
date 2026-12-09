import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { join } from "node:path";

export default function blockout(pi) {
  pi.on("before_provider_request", (event) => ({
    ...event.payload, temperature: 0, max_completion_tokens: 1024, max_tokens: 1024,
    chat_template_kwargs: { enable_thinking: false },
  }));
  pi.registerTool({
    name: "stage_blockout",
    label: "Stage a moving subject and an occluder",
    description: "Save a fresh Blender blockout using one animated ellipsoid and one stationary rock. All distances are metres along X.",
    parameters: { type: "object", properties: {
      start_x: {type:"number", minimum:-1, maximum:1},
      end_x: {type:"number", minimum:-1, maximum:1},
      rock_x: {type:"number", minimum:-1, maximum:1},
    }, required: ["start_x","end_x","rock_x"], additionalProperties: false },
    async execute(_id, args) {
      const file = process.env.GRTX_BLOCKOUT;
      if (existsSync(file)) throw new Error("A proposal for this shot already exists.");
      const cmd = ["-b", process.env.GRTX_FIXTURE, "-t", "2", "--python-exit-code", "1",
        "-P", join(process.env.GRTX_PILOT_DIR, "scene.py"), "--", "blockout", file, JSON.stringify(args)];
      execFileSync(process.env.GRTX_BLENDER, cmd, { timeout: 60000 });
      return {content: [{type:"text", text: JSON.stringify({saved: true, ...args})}], details: {}};
    },
  });
}
