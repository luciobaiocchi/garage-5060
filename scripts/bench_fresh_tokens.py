"""Measure single-user prefill and decode on a fresh synthetic document."""
import argparse
import hashlib
import json
import random
import time
from statistics import median
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from mixed_tasks import mixed


def post(url, payload):
    req = Request(url, data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=1800) as response:
        return json.load(response)


def heldout(target, seed):
    rng = random.Random(seed)
    marker = f"REF-{rng.randrange(10**7, 10**8)}"
    nonce = f"{rng.getrandbits(64):016x}"
    zones = ("north", "south", "east", "west")
    rows = [f"Entry {i} from {rng.choice(zones)}: {rng.randrange(10**6)} units."
            for i in range(target // 4)]

    def render(n):
        pos = (n * (25 + seed % 50)) // 100
        return '\n'.join([nonce, *rows[:pos], f"Audit reference: {marker}.",
                          *rows[pos:n], "Return the audit reference first and explain the ledger."])

    return render, len(rows), marker


def ledger(target, seed, repeat):
    rng = random.Random(seed)
    marker = f"M-{rng.randrange(100000, 999999)}"
    sectors = ("green", "amber", "blue", "violet")
    rows = [f"Record {i}: sector {rng.choice(sectors)}, checksum {rng.randrange(100000, 999999)}."
            for i in range(target // 5)]

    def render(n):
        pos = n // 2
        return '\n'.join([f"Archive {repeat}-{target}. Read the ledger.", *rows[:pos],
                          f"The unique audit marker is {marker}.", *rows[pos:n],
                          "Report the unique audit marker first, then explain in one paragraph how to verify the ledger.",
                          "Answer:"])

    return render, len(rows), marker


class PromptTooLong(ValueError):
    """The rendering server rejected this document at its context ceiling."""


def fit_document(endpoint, target, render, available, row_count, *, token_options=None):
    if row_count is not None:
        if not 0 <= row_count <= available:
            raise ValueError(f"Row count must be between 0 and {available}")
        return render(row_count), row_count
    low, high = 0, available
    while high - low > 1:
        mid = (high + low) // 2
        try:
            candidate = render(mid)
        except PromptTooLong:
            high = mid
            continue
        n = len(post(endpoint + "/tokenize", {"content": candidate, **(token_options or {})})["tokens"])
        if n <= target:
            low = mid
        else:
            high = mid
    return render(low), low


def document(workload, target, seed, repeat):
    if workload == "mixed":
        return mixed(target, seed, repeat)
    if workload == "ledger":
        render, available, marker = ledger(target, seed, repeat)
    elif workload in ("heldout", "chat-audit"):
        render, available, marker = heldout(target, seed)
    else:
        raise ValueError("Unknown workload")
    return render, available, lambda text: marker in text


def prepare_document(endpoint, target, seed, workload, repeat, row_count):
    render, available, correct = document(workload, target, seed, repeat)
    token_options = {"add_special": True}
    if workload == "chat-audit":
        render_document = render

        def render(count):
            messages = [{"role": "user", "content": render_document(count)}]
            try:
                return post(endpoint + "/apply-template", {
                    "messages": messages, "add_generation_prompt": True,
                    "chat_template_kwargs": {"enable_thinking": False},
                })["prompt"]
            except HTTPError as error:
                if error.code == 400:
                    rejection = json.loads(error.read()).get("error", {})
                    if rejection.get("code") == "context_length_exceeded":
                        raise PromptTooLong(rejection.get("message", "Context limit")) from error
                raise

        # The rendered template already contains its control tokens.
        token_options = {"add_special": False, "parse_special": True}
    prompt, rows = fit_document(endpoint, target, render, available, row_count,
                                token_options=token_options if workload == "chat-audit" else None)
    # Submit the exact token IDs we counted. This also lets older runtimes prove
    # a cold prefill when their timings omit the explicit prefix-cache count.
    tokens = post(endpoint + "/tokenize", {"content": prompt, **token_options})["tokens"]
    return prompt, tokens, rows, correct


def measure(endpoint, target, outputs, seed, *, workload="heldout", repeat=0, row_count=None,
            meter=None, native_serial=False):
    if meter:
        meter.phase("tokenize")
    prompt, tokens, rows, correct = prepare_document(endpoint, target, seed, workload, repeat, row_count)
    if meter:
        meter.request_start(f"scored-{repeat}")
    response = post(endpoint + "/completion", dict(
        prompt=tokens, n_predict=outputs, temperature=0, seed=seed, ignore_eos=True,
        cache_prompt=False, stream=False))
    received = time.monotonic()
    timing = response["timings"]
    prompt_n, output_n = timing["prompt_n"], timing["predicted_n"]
    if (response.get("truncated") or timing.get("cache_n", 0) != 0
            or prompt_n != len(tokens) or abs(prompt_n - target) > 64
            or output_n != outputs or output_n < 2):
        raise ValueError("Request did not meet the fresh input and fixed output budgets")
    if meter:
        meter.request_end(timing, output_n=output_n, cache_n=timing.get("cache_n"),
                          at=received, native_serial=native_serial)
    if not correct(response["content"]):
        if workload == "mixed":
            raise ValueError("Model failed the mixed task check")
        raise ValueError("Model did not recover the audit reference")
    return {"prompt_n": prompt_n, "output_n": output_n,
            "cache_n": 0, "marker_correct": True, "row_count": rows,
            "prefill_tps": prompt_n * 1000 / timing["prompt_ms"],
            "decode_tps": (outputs - 1) * 1000 / timing["predicted_ms"],
            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
            "token_ids_sha256": hashlib.sha256(json.dumps(tokens, separators=(",", ":")).encode()).hexdigest(),
            "draft_n": timing.get("draft_n")}


def main():
    import phase_metrics

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18087)
    parser.add_argument("--context", type=int, choices=[8192, 32768, 65536, 131072], default=32768)
    parser.add_argument("--output-tokens", type=int, default=128)
    parser.add_argument("--workload", choices=("heldout", "ledger", "mixed", "chat-audit"), default="heldout")
    parser.add_argument("--seed", type=int, help="override the workload's first campaign seed")
    parser.add_argument("--row-counts", metavar=("R0", "R1", "R2"), nargs=3, type=int,
                        help="reuse the document sizes printed by another run")
    parser.add_argument("--telemetry-dir", help="directory for aggregate telemetry (defaults to volatile storage)")
    parser.add_argument("--server-pid", type=int, help="override discovery of the local server process")
    parser.add_argument("--native-serial", action="store_true",
                        help="the engine reports separate, sequential prompt and generation wall times")
    args = parser.parse_args()
    if args.output_tokens < 2:
        parser.error("at least two output tokens are needed to measure decode")
    if args.workload == "mixed" and (args.context, args.output_tokens) != (8192, 512):
        parser.error("mixed uses --context 8192 --output-tokens 512")
    seed = args.seed
    if seed is None:
        seed = args.context * 31 if args.workload == "ledger" else 6137
    rows = args.row_counts or [None] * 3
    case_id = f"fresh-{args.workload}-{args.context}-{args.output_tokens}"
    with phase_metrics.observe(case_id, pid=args.server_pid or phase_metrics.listener_pid(args.port),
                               identity=dict(workload=args.workload, context=args.context, seed=seed),
                               ram=args.telemetry_dir) as meter:
        runs = [measure(f"http://127.0.0.1:{args.port}", args.context, args.output_tokens, seed + i,
                        workload=args.workload, repeat=i, row_count=rows[i], meter=meter,
                        native_serial=args.native_serial) for i in range(3)]
    result = {key: median(r[key] for r in runs) for key in ("prefill_tps", "decode_tps")}
    print(json.dumps({**result, "phase_metric_ref": meter.receipt_ref(), "workload": args.workload, "first_seed": seed,
                      "row_counts": [r["row_count"] for r in runs],
                      "prompt_tokens": [r["prompt_n"] for r in runs],
                      "prompt_sha256": [r["prompt_sha256"] for r in runs],
                      "token_ids_sha256": [r["token_ids_sha256"] for r in runs]}))


if __name__ == "__main__":
    main()
