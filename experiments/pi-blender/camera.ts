import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";

export default function cameraTools(pi) {
  const root = process.env.GRTX_PILOT_DIR;
  const specs = JSON.parse(readFileSync(join(root, "camera-tools.json"), "utf8"));
  let calls = 0;
  let turns = 0;
  pi.on("before_provider_request", (event) => {
    if (++turns > 4) throw new Error("Pilot turn limit reached");
    return { ...event.payload, temperature: 0, max_tokens: 512, cache_prompt: false,
      chat_template_kwargs: { enable_thinking: false } };
  });
  for (const { function: spec } of specs) {
    pi.registerTool({
      ...spec,
      label: spec.name,
      async execute(_id, args) {
        if (++calls > 4) throw new Error("Pilot tool limit reached");
        const result = execFileSync("python3", [join(root, "worker.py"), spec.name, JSON.stringify(args)],
          { encoding: "utf8", timeout: 125000 }).trim();
        return { content: [{ type: "text", text: result }], details: {} };
      },
    });
  }
}
