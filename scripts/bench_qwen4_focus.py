"""Replay the two independent chat inputs of a measured Qwen4 DFlash2 profile."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median

from bench_fresh_tokens import post, prepare_document

RECIPE = Path(__file__).resolve().parents[1] / "configs/recommended/qwen4-32768-chat-audit.json"


def ids_digest(tokens):
    return hashlib.sha256(json.dumps(tokens, separators=(",", ":")).encode()).hexdigest()


def warm_up(endpoint, settings):
    warm = post(endpoint + "/tokenize", {
        "content": "Name the days of the week and describe one ordinary activity for each day.", "add_special": True})["tokens"]
    post(endpoint + "/completion", dict(settings, prompt=warm, n_predict=32))


def measure(endpoint, checked, context=32768):
    settings = dict(temperature=0, seed=6173, cache_prompt=False, return_tokens=True, stream=False)
    warm_up(endpoint, settings)
    prefill, decode, elapsed = [], [], []
    for index, doc in enumerate(checked["documents"], 1):
        _, ids, _, correct = prepare_document(endpoint, context, doc["seed"], "chat-audit", index, doc["rows"])
        if ids_digest(ids) != doc["input_ids_sha256"]:
            raise ValueError(f"Chat input IDs differ for seed {doc['seed']}")
        result = post(endpoint + "/completion", dict(settings, prompt=ids, n_predict=128))
        t = result["timings"]
        if (result.get("truncated") or t["prompt_n"] != len(ids) or t.get("cache_n", 0) != 0
                or t["predicted_n"] != 128 or len(result.get("tokens", [])) != 128 or not correct(result["content"])
                or t.get("draft_n", 0) <= 0 or t.get("draft_n_accepted", 0) <= 0
                or ids_digest(result["tokens"]) != doc["output_ids_sha256"]):
            raise ValueError(f"Fresh generation, retrieval or token IDs differ for seed {doc['seed']}")
        prefill.append(1000 * len(ids) / t["prompt_ms"])
        decode.append(1000 * (t["predicted_n"] - 1) / t["predicted_ms"])
        elapsed.append(t["prompt_ms"] / 1000)
    return dict(correct_documents=len(decode), prefill_tps_p50=median(prefill), decode_tps_p50=median(decode),
                native_prompt_seconds_p50=median(elapsed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:18087")
    parser.add_argument("--recipe", type=Path, default=RECIPE, help="Qwen4 DFlash2 recipe with verified documents")
    a = parser.parse_args()
    doc = json.loads(a.recipe.read_text())
    checked = doc["quantizations"]["UD-IQ1_S"]["profiles"][0]["verification"]
    print(json.dumps(measure(a.url.rstrip("/"), checked, doc["prompt_tokens_target"]), indent=2))
