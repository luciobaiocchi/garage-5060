"""Reproduce a pinned NInfer profile from the inference library."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["fetch", "verify", "command", "serve"])
    parser.add_argument("--manifest", type=Path, default=ROOT / "configs/library/qwen4-5060.json")
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--profile", default="baseline")
    parser.add_argument("--port", type=int, default=18084)
    args = parser.parse_args()
    cfg = json.loads(args.manifest.read_text())
    models = args.models.resolve()
    files = cfg["artifacts"]
    if args.profile not in cfg["profiles"]:
        parser.error("Unknown profile: " + args.profile)
    if args.action == "fetch":
        models.mkdir(parents=True, exist_ok=True)
    if args.action in ("fetch", "verify", "serve"):
        for artifact in files.values():
            path = models / artifact["file"]
            pending = path.with_suffix(path.suffix + ".partial")
            if args.action == "fetch" and not path.exists():
                url = "https://huggingface.co/{repository}/resolve/{revision}/{file}".format(**artifact)
                subprocess.run(["curl", "-fLsS", "--retry", "4", "-C", "-", "-o", pending, url], check=True)
                check = pending
            else:
                check = path
            with check.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != artifact["sha256"]:
                    raise SystemExit(f"SHA-256 mismatch: {check}")
            if check == pending:
                pending.rename(path)
    if args.action in ("serve", "command"):
        command = ["docker", "run", "--rm", "--gpus", "all", "-p", f"127.0.0.1:{args.port}:8080",
                   "-v", f"{models}:/models:ro", cfg["image"], "serve", "/models/" + files["model"]["file"],
                   "--ngram-table", "/models/" + files["table"]["file"], "--host", "0.0.0.0", "--port", "8080",
                   *cfg["server_args"], *cfg["profiles"][args.profile]]
        if args.action == "command":
            print(shlex.join(command))
        else:
            os.execvp(command[0], command)


if __name__ == "__main__":
    main()
