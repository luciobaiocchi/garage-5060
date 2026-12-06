"""Reproduce the published IQ1 Qwen4 model with its Q8_0 DFlash2 draft component."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from uuid import UUID

RECIPE = Path(__file__).resolve().parents[1] / "configs/recommended/qwen4-32768-chat-audit.json"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verified(path, expected):
    if not path.exists():
        return False
    if digest(path) != expected:
        raise ValueError(f"Checksum mismatch for {path}")
    return True


def download(directory, item):
    name = item["file"]
    if Path(name).name != name or not item["url"].startswith("https://"):
        raise ValueError("Invalid source artifact")
    output = directory / name
    if verified(output, item["sha256"]):
        return output
    partial = directory / (name + ".download-part")
    for attempt in range(2):
        command = ["curl", "--fail", "--location", "--retry", "3", "--continue-at", "-", "--output", str(partial), item["url"]]
        try:
            subprocess.run(command, check=True)
        except subprocess.CalledProcessError:
            if partial.is_file() and digest(partial) == item["sha256"]:
                partial.replace(output)
                return output
            raise
        if digest(partial) == item["sha256"]:
            partial.replace(output)
            return output
        partial.unlink()
    raise ValueError(f"Downloaded bytes differ from the pinned checksum for {name}")


def prepare(assets, converter):
    recipe = json.loads(RECIPE.read_text())
    cfg = recipe["quantizations"]["UD-IQ1_S"]["profiles"][0]["configuration"]
    model = cfg["args"][0]
    table = cfg["args"][cfg["args"].index("--ngram-table") + 1]
    metadata = recipe["artifacts"][model]
    conversion = metadata["generated_by"]
    assets.mkdir(parents=True, exist_ok=True)
    with (assets / ".prepare-qwen4.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        download(assets, {"file": table, **recipe["artifacts"][table]})
        if verified(assets / model, metadata["sha256"]):
            return
        inputs = assets / "qwen4-dflash2-inputs"
        inputs.mkdir(exist_ok=True)
        for item in conversion["inputs"]:
            download(inputs, item)
        repo = conversion["converter_repository"]
        pin = conversion["converter_commit"]
        if not converter.exists():
            subprocess.run(["git", "clone", "--no-checkout", repo, converter], check=True)
            subprocess.run(["git", "-C", converter, "checkout", "--detach", pin], check=True)
        def git(*args):
            return subprocess.check_output(["git", "-C", converter, *args], text=True).strip()
        if git("rev-parse", "HEAD") != pin or git("status", "--porcelain", "--untracked-files=normal", "--", "tools", "scripts/pods"):
            raise ValueError("Use the pinned clean converter checkout")
        # Give the output its measured deterministic identifier before upstream writes the header.
        artifact_id = str(UUID(conversion["artifact_id"]))
        code = ("from uuid import UUID; import tools.artifact.writer as w; "
                f"w.uuid4=lambda:UUID('{artifact_id}'); "
                "from scripts.pods.attach_dflash2 import main; main()")
        recorded = conversion["command"]
        if recorded[:3] != ["python3", "-c", code] or recorded[-2:] != ["--output", "{assets}/" + model]:
            raise ValueError("Converter command differs from the published DFlash2 recipe")
        with tempfile.TemporaryDirectory(dir=assets, prefix=".qwen4-dflash2-") as tmp:
            out = Path(tmp) / model
            args = [value.replace("{assets}", str(inputs)) for value in recorded[3:-2]]
            subprocess.run([sys.executable, "-c", code, *args, "--output", out], cwd=converter, check=True)
            if out.stat().st_size != metadata["bytes"] or not verified(out, metadata["sha256"]):
                raise ValueError("The generated model differs from the selected artifact")
            out.replace(assets / model)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--converter", required=True, type=Path, help="new directory or a clean checkout at the pinned conversion revision")
    args = parser.parse_args()
    prepare(args.assets.resolve(), args.converter.resolve())
