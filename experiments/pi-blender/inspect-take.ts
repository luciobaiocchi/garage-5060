import { execFileSync } from "node:child_process";

export default function inspectTake(pi) {
  pi.registerTool({
    name: "inspect_take",
    label: "Inspect encoded take",
    description: "Read the actual stream metadata from the last local video. Returns no visual assessment.",
    parameters: { type: "object", properties: {}, additionalProperties: false },
    async execute() {
      const probe = execFileSync("ffprobe", ["-v", "error", "-select_streams", "v:0", "-count_frames",
        "-show_entries", "stream=width,height,r_frame_rate,nb_read_frames", "-of", "json",
        process.env.GRTX_PILOT_TAKE], { encoding: "utf8" });
      return { content: [{ type: "text", text: probe.trim() }], details: {} };
    },
  });
}
