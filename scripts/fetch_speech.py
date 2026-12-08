"""Fetch the weights for one Garage 5060 speech profile."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile


CATALOG = Path(__file__).resolve().parents[1] / "configs/speech/artifacts.json"
SOURCES = json.loads(CATALOG.read_text())


def verify(path, expected):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
            raise ValueError(f"SHA-256 mismatch for {path}")


def fetch(engine, assets):
    folder = assets / engine
    folder.mkdir(exist_ok=True, parents=True)
    for name, artifact in SOURCES[engine].items():
        target = folder / name
        expected = artifact["sha256"]
        if target.is_file() and target.stat().st_size:
            verify(target, expected)
            continue
        with NamedTemporaryFile(dir=folder, delete=False) as temp:
            path = Path(temp.name)
        try:
            subprocess.run(["curl", "-fL", "--retry", "3", "-o", str(path), artifact["url"]], check=True)
            verify(path, expected)
            path.replace(target)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=Path("models/speech"))
    parser.add_argument("engine", choices=SOURCES)
    args = parser.parse_args()
    fetch(args.engine, args.assets)
