"""Start the Qwen4 voice profile with room for a resident CUDA transcriber."""

import argparse
import json
from pathlib import Path

from replay_recommendation import required_artifacts, select, serve, verified_source_executable, verify

RECIPE = Path(__file__).resolve().parents[1] / "configs/recommended/qwen4-32768-chat-audit.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", choices=("8k", "32k"), default="8k")
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--executable", required=True, help="Verified NInfer launcher from the Qwen4 32K guide")
    args = parser.parse_args()
    doc = json.loads(RECIPE.read_text())
    cfg = select(doc, "UD-IQ1_S", "balanced")["configuration"]
    flags = cfg["args"]
    flags[flags.index("--max-context") + 1] = "8192" if args.context == "8k" else "33024"
    flags[flags.index("--prefill-chunk") + 1] = "512"
    binary = verified_source_executable(cfg["source_build"], args.executable)
    assets = args.assets.resolve()
    files = required_artifacts(cfg, doc["artifacts"])
    verify(assets, files)
    return serve(cfg, assets, files, binary)


if __name__ == "__main__":
    raise SystemExit(main())
