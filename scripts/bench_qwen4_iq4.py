"""Measure single-user Qwen4 coding-prompt decode on a running local server."""
import argparse
from statistics import median

from bench_fresh_tokens import post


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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:18636")
    url = parser.parse_args().url.rstrip("/")
    for index, prompt in enumerate(SHORT_PROMPTS):
        count, rate = measure(url, prompt, 128)
        label = "warm-up" if index == 0 else f"short {index}"
        print(f"{label}: {count} in, 128 out, {rate:.2f} tok/s")
    rates = []
    for index, prompt in enumerate(LONG_OUTPUT_PROMPTS, 1):
        count, rate = measure(url, prompt, 512)
        rates.append(rate)
        print(f"long output {index}: {count} in, 512 out, {rate:.2f} tok/s")
    print(f"Median decode across three 512-token outputs: {median(rates):.2f} tok/s")
