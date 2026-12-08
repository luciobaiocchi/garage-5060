import { writeFileSync } from "node:fs";

export default function boatPlanner(pi) {
  pi.on("before_provider_request", (event) => ({
    ...event.payload, temperature: 0, cache_prompt: false, max_tokens: 1024, max_completion_tokens: 1024,
    chat_template_kwargs: { enable_thinking: false },
  }));
  pi.registerTool({
    name: "stage_boat", label: "Stage the river shot",
    description: "Save five successive XY positions of the boat centre at 0, 2, 4, 6, 8 seconds, in metres. The two gate posts are at x=-1.1 and +1.1, y=0. The water spans x=-3 to 3, y=-2.5 to 3. Camera looks from (0,-6.5,1.65) toward the gate, drifting slightly right. Positive Y is behind the gate. Boat length 0.86 m. Use five distinct positions and keep the path clear of wood.",
    parameters: {type:"object",properties:{points:{type:"array",minItems:5,maxItems:5,
      items:{type:"object",properties:{x:{type:"number",minimum:-3,maximum:3},
        y:{type:"number",minimum:-2.5,maximum:3}},required:["x","y"],additionalProperties:false}}},
      required:["points"],additionalProperties:false},
    async execute(_id, args) {
      writeFileSync(process.env.GRTX_BOAT_PLAN, JSON.stringify(args.points, null, 2), {flag:"wx"});
      return {content:[{type:"text",text:"Waypoints saved."}],details:{}};
    },
  });
}
