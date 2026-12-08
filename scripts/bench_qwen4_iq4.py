"""Measure single-user Qwen4 coding-prompt decode on a running local server."""
import argparse
import json
from statistics import median

from bench_fresh_tokens import post, prepare_document
from bench_qwen4_focus import RECIPE, ids_digest, warm_up


SHORT_PROMPTS = (
    "Write a Python function that merges two sorted lists and preserves duplicates.",
    "Write a Python function returning the shortest path between two nodes of an unweighted directed graph.",
    "Write a Python function that returns all overlapping occurrences of a pattern in a string.",
)

LONG_OUTPUT_PROMPTS = (
    "Implement a streaming UTF-8 line reader in Python, with tests for chunks splitting a codepoint.",
    "Implement a bounded LRU cache in Python and test eviction, replacement and missing keys.",
    "Implement a thread-safe task queue and include tests for worker shutdown and task completion.",
)


def measure(endpoint, prompt, output_tokens):
    result = post(endpoint + "/completion", {
        "prompt": prompt, "temperature": 0, "seed": 5060, "cache_prompt": False,
        "n_predict": output_tokens, "ignore_eos": True,
    })
    t = result["timings"]
    if result.get("truncated") or t.get("cache_n") != 0 or t["predicted_n"] != output_tokens:
        raise ValueError("Completion did not meet the fresh prompt and fixed output budgets")
    return t["prompt_n"], t["predicted_per_second"]


def audit(endpoint, reference_recipe):
    recipe = json.loads(reference_recipe.read_text(encoding="utf-8"))
    docs = recipe["quantizations"]["UD-IQ1_S"]["profiles"][0]["verification"]["documents"]
    prefill, decode = [], []
    for index, doc in enumerate(docs, 1):
        _, tokens, _, correct = prepare_document(
            endpoint, recipe["prompt_tokens_target"], doc["seed"], "chat-audit", index, doc["rows"])
        if ids_digest(tokens) != doc["input_ids_sha256"]:
            raise ValueError(f"Input IDs differ from the published IQ1 document {index}")
        result = post(endpoint + "/completion", {
            "prompt": tokens, "n_predict": 128, "temperature": 0, "seed": 6173,
            "ignore_eos": True, "cache_prompt": False,
        })
        t = result["timings"]
        if (result.get("truncated") or t.get("cache_n") != 0 or t["prompt_n"] != len(tokens)
                or t["predicted_n"] != 128 or not correct(result["content"])):
            raise ValueError(f"Document {index} failed the retrieval or token budget check")
        prefill.append(1000 * len(tokens) / t["prompt_ms"])
        decode.append(127000 / t["predicted_ms"])
        print(f"Document {index}: retrieved marker, {len(tokens)} fresh tokens, "
              f"prefill {prefill[-1]:.2f} tok/s, decode {decode[-1]:.2f} tok/s")
    print(f"Median: {median(prefill):.2f} tok/s prefill, {median(decode):.2f} tok/s decode")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:18636")
    audit_options = parser.add_mutually_exclusive_group()
    audit_options.add_argument("--audit-32k", action="store_true",
                        help="After the short prompts, replay the two published 32K input documents")
    audit_options.add_argument("--audit-128k", action="store_true",
                              help="Replay the two 128K documents from the IQ1 audit on this server")
    args = parser.parse_args()
    url = args.url.rstrip("/")
    if args.audit_128k:
        warm_up(url, dict(temperature=0, seed=6173, cache_prompt=False, return_tokens=True,
                          stream=False, ignore_eos=True))
        audit(url, RECIPE.with_name("qwen4-131072-chat-audit.json"))
        raise SystemExit(0)
    for index, prompt in enumerate(SHORT_PROMPTS):
        count, rate = measure(url, prompt, 128)
        label = "warm-up" if index == 0 else f"short {index}"
        print(f"{label}: {count} in, 128 out, {rate:.2f} tok/s")
    if args.audit_32k:
        audit(url, RECIPE)
        raise SystemExit(0)
    rates = []
    for index, prompt in enumerate(LONG_OUTPUT_PROMPTS, 1):
        count, rate = measure(url, prompt, 512)
        rates.append(rate)
        print(f"long output {index}: {count} in, 512 out, {rate:.2f} tok/s")
    print(f"Median decode across three 512-token outputs: {median(rates):.2f} tok/s")
