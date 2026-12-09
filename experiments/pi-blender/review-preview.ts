import { execFileSync } from "node:child_process";
import { join } from "node:path";

export default function previewReview(pi) {
  pi.on("before_provider_request", (event) => ({
    ...event.payload, temperature: 0, max_tokens: 1024, max_completion_tokens: 1024,
    chat_template_kwargs: { ...event.payload.chat_template_kwargs, enable_thinking: false },
  }));
  pi.registerTool({
    name: "review_preview",
    label: "Compare preview and intended look",
    description: "Sample the bound video and compare its palette and exposure with the bound colour reference. Returns evidence and frame times. Motion and realism require visual review.",
    parameters: { type: "object", properties: {}, additionalProperties: false },
    async execute() {
      const args = [join(process.env.GRTX_PILOT_DIR, "review_preview.py"), process.env.GRTX_PILOT_TAKE];
      if (process.env.GRTX_LOOK_REFERENCE) args.push("--reference", process.env.GRTX_LOOK_REFERENCE);
      const output = execFileSync("python3", args, { encoding: "utf8", timeout: 120000 });
      return { content: [{ type: "text", text: output.trim() }], details: JSON.parse(output) };
    },
  });
}
