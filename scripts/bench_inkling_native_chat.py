"""Replay one signed Inkling native chat document on a fresh instance of the recommended server."""
import argparse
import hashlib
import json
import math
import re
import time
from pathlib import Path
from urllib.request import Request, urlopen

import phase_metrics
from bench_fresh_tokens import heldout, post


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def correct(visible, reference):
    text = visible.split("<|content_model_end_sampling|>", 1)[0]
    if "<|" in text:
        blocks = re.findall(r"<\|content_text\|>(.*?)(?:<\|end_message\|>|\Z)", text, re.S)
        text = " ".join(blocks)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    code = re.compile(r"(?<![\w-])REF-[0-9]{8}(?![\w-])")
    return bool(lines and reference in code.findall(lines[0]) and set(code.findall(text)) == {reference})


def replay(recipe, endpoint, seed, meter):
    measured = recipe["measurement"]
    signed = next((row for row in measured["documents"] if row["seed"] == seed), None)
    if signed is None:
        raise ValueError(f"Unknown seed. The recipe measured {[row['seed'] for row in measured['documents']]}")
    sampler = measured["sampling"]
    meter.phase("tokenize")
    control = post(endpoint + "/tokenize", {
        "content": sampler["token_text"], "parse_special": True, "add_special": False})
    if control["tokens"] != [sampler["single_banned_token"]]:
        raise ValueError("The live tokenizer differs from the measured reasoning-channel control")
    render, _, reference = heldout(recipe["prompt_tokens_target"], seed)
    text = render(signed["document_rows"])
    body = {"messages": [{"role": "user", "content": text}],
            "chat_template_kwargs": {"reasoning_effort": "none", "enable_thinking": False}}
    rendered = post(endpoint + "/apply-template", dict(body, add_generation_prompt=True))["prompt"]
    if sha(rendered) != signed["rendered_sha256"]:
        raise ValueError("The live chat template produced a different input")
    for add_special in (False, True):
        ids = post(endpoint + "/tokenize", {
            "content": rendered, "parse_special": True, "add_special": add_special})["tokens"]
        if (len(ids) == signed["prompt_tokens"]
                and sha(json.dumps(ids, separators=(",", ":"))) == signed["input_ids_sha256"]):
            break
    else:
        raise ValueError("The running tokenizer differs from the measured tokenizer")
    payload = dict(body, seed=seed, temperature=0, max_tokens=128, ignore_eos=True,
                   cache_prompt=False, stream=True, stream_options={"include_usage": True})
    request = Request(endpoint + "/v1/chat/completions", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    started = time.monotonic()
    meter.request_start("native-chat", streaming=True, at=started)
    visible = []
    reasoning_chars = 0
    first = first_visible = finish = None
    usage = {}
    timings = {}
    done = False
    with urlopen(request, timeout=600) as response:
        for line in response:
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                done = True
                break
            event = json.loads(data)
            if "error" in event:
                raise ValueError(event["error"])
            usage = event.get("usage") or usage
            timings = event.get("timings") or timings
            for entry in event.get("choices", []):
                if entry.get("index", 0) != 0:
                    raise ValueError("Unexpected second chat choice")
                delta = entry.get("delta") or {}
                content = delta.get("content") or ""
                reasoning = delta.get("reasoning_content") or delta.get("reasoning") or ""
                if content or reasoning:
                    now = time.monotonic()
                    meter.stream_event(at=now)
                    if first is None:
                        first = now
                    if content and first_visible is None:
                        first_visible = now
                    visible.append(content)
                    reasoning_chars += len(reasoning)
                finish = entry.get("finish_reason") or finish
    end = time.monotonic()
    if (not done or first is None or finish != "length" or timings.get("cache_n", 0) != 0
            or (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0) != 0
            or timings.get("prompt_n") != len(ids) or usage.get("prompt_tokens") != len(ids)
            or usage.get("completion_tokens") != 128 or timings.get("predicted_n") != 128):
        raise ValueError("Request did not meet the signed fresh-input and fixed-output budgets")
    if any(not isinstance(timings.get(k), (int, float)) or not math.isfinite(timings[k]) or timings[k] <= 0
           for k in ("prompt_ms", "predicted_ms")):
        raise ValueError("Missing or invalid native phase timings")
    meter.request_end(timings, output_n=128, cache_n=0, at=end, native_serial=True)
    text = "".join(visible)
    return dict(seed=seed, correct=correct(text, reference) and reasoning_chars == 0,
                visible_chars=len(text), reasoning_chars=reasoning_chars, prompt_tokens=len(ids), output_tokens=128,
                prefill_tps=1000 * len(ids) / timings["prompt_ms"], decode_tps=127000 / timings["predicted_ms"],
                request_ms=(end-started)*1000, ttft_ms=(first-started)*1000,
                first_visible_ms=None if first_visible is None else (first_visible-started)*1000)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--port", type=int, default=18087)
    parser.add_argument("--telemetry-dir", type=Path, help="directory for aggregate phase measurements")
    parser.add_argument("--server-pid", type=int, help="override discovery of the local server process")
    args = parser.parse_args()
    with phase_metrics.observe(f"inkling-native-chat-{args.seed}", engine="llama",
                               pid=args.server_pid or phase_metrics.listener_pid(args.port),
                               identity={"seed": args.seed, "model": "inkling", "workload": "native-chat-audit"},
                               ram=args.telemetry_dir) as meter:
        result = replay(json.loads(args.recipe.read_text()), f"http://127.0.0.1:{args.port}", args.seed, meter)
    print(json.dumps(dict(result, phase_metric_ref=meter.receipt_ref()), indent=2))
    raise SystemExit(0 if result["correct"] else 1)
