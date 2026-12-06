"""Measure single-user prefill and decode on a fresh synthetic document."""
import argparse
import hashlib
import json
import random
from statistics import median
from urllib.request import Request, urlopen


def post(url, payload):
    req = Request(url, data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=1800) as response:
        return json.load(response)


def make_document(endpoint, target, seed):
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

    low, high = 0, len(rows)
    while high - low > 1:
        mid = (high + low) // 2
        n = len(post(endpoint + "/tokenize", {"content": render(mid)})["tokens"])
        if n <= target:
            low = mid
        else:
            high = mid
    return render(low), marker


def measure(endpoint, target, outputs, seed):
    prompt, marker = make_document(endpoint, target, seed)
    # Submit the exact token IDs we counted. This also lets older runtimes prove
    # a cold prefill when their timings omit the explicit prefix-cache count.
    tokens = post(endpoint + "/tokenize", {"content": prompt, "add_special": True})["tokens"]
    response = post(endpoint + "/completion", dict(
        prompt=tokens, n_predict=outputs, temperature=0, seed=seed, ignore_eos=True,
        cache_prompt=False, stream=False))
    timing = response["timings"]
    prompt_n, output_n = timing["prompt_n"], timing["predicted_n"]
    if (response.get("truncated") or timing.get("cache_n", 0) != 0
            or prompt_n != len(tokens) or abs(prompt_n - target) > 64
            or output_n != outputs or output_n < 2):
        raise ValueError("Request did not meet the fresh input and fixed output budgets")
    if marker not in response["content"]:
        raise ValueError("Model did not recover the audit reference")
    return {"prompt_n": prompt_n, "output_n": output_n,
            "cache_n": 0, "marker_correct": True,
            "prefill_tps": prompt_n * 1000 / timing["prompt_ms"],
            "decode_tps": (outputs - 1) * 1000 / timing["predicted_ms"],
            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18087)
    parser.add_argument("--context", type=int, choices=[8192, 32768, 65536, 131072], default=32768)
    parser.add_argument("--output-tokens", type=int, default=128)
    parser.add_argument("--seed", type=int, default=6137)
    args = parser.parse_args()
    if args.output_tokens < 2:
        parser.error("at least two output tokens are needed to measure decode")
    runs = [measure(f"http://127.0.0.1:{args.port}", args.context, args.output_tokens, args.seed + i)
            for i in range(3)]
    result = {key: median(r[key] for r in runs) for key in ("prefill_tps", "decode_tps")}
    print(json.dumps({**result, "prompt_sha256": [r["prompt_sha256"] for r in runs]}))


if __name__ == "__main__":
    main()
