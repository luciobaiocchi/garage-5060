import { randomBytes } from "node:crypto";
import { writeFileSync } from "node:fs";

// A read-only probe. The runner compares the final reply with the tool's receipt.
export default function register(pi) {
  pi.registerTool({
    name: "inspect_shot",
    label: "Inspect shot",
    description: "Read a local shot and return its receipt.",
    parameters: {
      type: "object",
      properties: { shot: { type: "string" } },
      required: ["shot"],
    },
    async execute(callId, args) {
      if (args.shot !== "pond_01") throw new Error("Unknown shot. Available: pond_01");
      const receipt = randomBytes(8).toString("hex");
      writeFileSync(process.env.GRTX_PROBE_RECEIPT, JSON.stringify({ callId, receipt }), { flag: "wx" });
      return { content: [{ type: "text", text: JSON.stringify({ receipt }) }], details: {} };
    },
  });
}
