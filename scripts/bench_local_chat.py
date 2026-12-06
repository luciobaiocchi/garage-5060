"""Measure sequential streaming requests to a local OpenAI-compatible engine."""
import argparse
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen


PROMPTS = {
    "arithmetic": "Quanto fa 17 più 25? Scrivi solo il numero.",
    "prose": "Spiega in italiano perché la Luna mostra quasi sempre la stessa faccia alla Terra. Scrivi un breve paragrafo.",
    "code": "Write a Python function that returns all prime integers up to n. Include the function only.",
}


def run(base, model, prompt, *, meter=None, label=None):
    payload = dict(model=model, messages=[dict(role="user", content=prompt)], temperature=0,
                   max_tokens=128, stream=True, stream_options={"include_usage": True},
                   reasoning_effort="none", chat_template_kwargs={"enable_thinking": False})
    request = Request(base + "/chat/completions", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    start = time.monotonic()
    if meter:
        meter.request_start(label, streaming=True, at=start)
    first = last = None
    content = []
    usage = {}
    finished = False
    with urlopen(request, timeout=300) as response:
        for line in response:
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                finished = True
                break
            event = json.loads(data)
            usage = event.get("usage") or usage
            if meter and any((c.get("delta") or {}).get("content") or
                             (c.get("delta") or {}).get("reasoning_content") for c in event.get("choices", [])):
                meter.stream_event()
            for choice in event.get("choices", []):
                part = choice.get("delta", {}).get("content")
                if part:
                    last = time.monotonic()
                    if first is None:
                        first = last
                    content.append(part)
    if meter:
        meter.request_end(output_n=usage.get("completion_tokens"), at=time.monotonic())
    if not finished or first is None:
        raise RuntimeError("Incomplete streamed answer")
    tokens = usage.get("completion_tokens", 0)
    return dict(answer="".join(content), usage=usage, ttft_s=first-start, elapsed_s=time.monotonic()-start,
                estimated_decode_tps=(tokens-1)/(last-first) if tokens > 1 and last > first else None)


def main():
    import phase_metrics

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18084)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--telemetry-dir", type=Path, help="directory for aggregate telemetry")
    parser.add_argument("--server-pid", type=int, help="override discovery of the local server process")
    args = parser.parse_args()
    base = f"http://127.0.0.1:{args.port}/v1"
    with urlopen(base + "/models", timeout=10) as response:
        model = json.load(response)["data"][0]["id"]
    with args.output.open("x") as output, phase_metrics.observe(
        f"local-chat-{args.profile}", pid=args.server_pid or phase_metrics.listener_pid(args.port),
        identity=dict(model=model, profile=args.profile), ram=args.telemetry_dir
    ) as meter:
        meter.phase("idle")
        for repeat in range(4):
            for name, prompt in PROMPTS.items():
                label = f"{'warmup' if repeat == 0 else 'scored'}-{repeat}-{name}"
                result = run(base, model, prompt, meter=meter, label=label)
                record = dict(model=model, profile=args.profile, workload=name, prompt=prompt,
                              repetition=repeat, warmup=repeat == 0, phase_metric_ref=meter.receipt_ref(),
                              phase_request_label=label, **result)
                print(json.dumps(record, ensure_ascii=False), file=output, flush=True)
                if name == "arithmetic" and result["answer"].strip().strip(".") != "42":
                    raise RuntimeError("Arithmetic smoke test failed; inspect recorded answer")


if __name__ == "__main__":
    main()
