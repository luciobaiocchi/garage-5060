"""Replay a fresh 32K Qwen retrieval while keeping Whisper loaded on the GPU."""

import argparse
import json
from pathlib import Path

from bench_fresh_tokens import post, prepare_document
from bench_qwen4_focus import RECIPE, ids_digest
from speech import load_asr

SAMPLE = RECIPE.parents[2] / "docs/assets/speech/kokoro.wav"
REFERENCE = "what color do you get when you mix red and white paint"


def check(args):
    transcribe = load_asr(args.stt, args.assets)
    before = transcribe(SAMPLE)
    recipe = json.loads(RECIPE.read_text())
    profile = recipe["quantizations"]["UD-IQ1_S"]["profiles"][0]
    doc = profile["verification"]["documents"][0]
    endpoint = args.endpoint.rstrip("/")
    _, ids, _, correct = prepare_document(endpoint, 32768, doc["seed"], "chat-audit", 1, doc["rows"])
    if ids_digest(ids) != doc["input_ids_sha256"]:
        raise ValueError("The tokenized input differs from the published retrieval fixture")
    result = post(endpoint + "/completion", dict(
        prompt=ids, n_predict=128, seed=6173, temperature=0, cache_prompt=False,
        return_tokens=True, stream=False,
    ))
    after = transcribe(SAMPLE)
    timing = result["timings"]
    if (result.get("truncated") or timing["prompt_n"] != len(ids) or timing.get("cache_n") != 0
            or timing["predicted_n"] != 128 or not correct(result["content"])):
        raise ValueError("The LLM failed the full-context retrieval or token-count check")
    if any(text.lower().strip().rstrip("?") != REFERENCE for text in (before, after)):
        raise ValueError(f"Unexpected transcription before or after retrieval: {before!r}, {after!r}")
    print(json.dumps({"stt": args.stt, "transcript": after, "retrieval_passed": True,
                      "timings": timing}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=Path("models/speech"))
    parser.add_argument("--stt", choices=("whisper-int8", "whisper"), default="whisper-int8")
    parser.add_argument("--endpoint", default="http://127.0.0.1:18087")
    check(parser.parse_args())
