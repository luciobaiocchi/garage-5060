"""Plan and confirm a single model download using pinned artifact manifests."""
import argparse
import fcntl
import os
from pathlib import Path
import shutil
import subprocess
import sys

from artifact_integrity import verify

# Direct recipe calls and the installed CLI share the same catalog.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grx import setting  # noqa: E402
from grx.weights import media_files  # noqa: E402


def partial_file(target):
    return target.with_name(target.name + ".part")


def file_size(path):
    return path.stat().st_size if path.is_file() else 0


def plan(files, assets, shared):
    rows = []
    for name, item in files.items():
        target = assets / name
        size = file_size(target)
        if size and size != item["bytes"]:
            raise ValueError(f"Unexpected size for {target}. Move it aside or choose another folder.")
        source = None
        if not size:
            for folder in shared:
                candidate = folder / name
                if candidate != target and file_size(candidate) == item["bytes"]:
                    source = candidate
                    break
        remaining = max(0, item["bytes"] - file_size(partial_file(target)))
        rows.append((target, item, source, 0 if size or source else remaining))
    return rows


def available_folder(path):
    while not path.exists():
        path = path.parent
    return path


def gib(size):
    return f"{size / 2**30:.2f} GiB"


def obtain(target, item, source):
    size = item["bytes"]
    if file_size(target):
        verify(target, item["sha256"], size)
        return
    partial = partial_file(target)
    if source:
        verify(source, item["sha256"], size)
        # Reuse across tasks on the same filesystem without duplicating weights.
        try:
            if target.is_file() and target.stat().st_size == 0:
                target.unlink()
            os.link(source, target)
            return
        except OSError:
            if shutil.disk_usage(target.parent).free < size:
                raise ValueError(f"Need {gib(size)} free to copy {source}.")
            shutil.copyfile(source, partial)
    else:
        if file_size(partial) > size:
            raise ValueError(f"Oversized partial download at {partial}. Move it aside to retry.")
        if file_size(partial) < size:
            subprocess.run(["curl", "--fail", "--location", "--retry", "3", "--continue-at", "-",
                            "--output", str(partial), item["url"]], check=True)
    try:
        verify(partial, item["sha256"], size)
    except ValueError:
        partial.unlink(missing_ok=True)
        raise
    partial.replace(target)


def assist(files, assets, shared=()):
    rows = plan(files, assets, shared)
    folder = available_folder(assets)
    network = sum(row[3] for row in rows)
    needed = network
    print(f"Model folder: {assets}")
    for target, item, source, remaining in rows:
        status = "present" if file_size(target) else f"reuse {source}" if source else f"download {gib(remaining)}"
        print(f"  {target.relative_to(assets)} · {status}")
        if source and source.stat().st_dev != folder.stat().st_dev:
            needed += item["bytes"]
    free = shutil.disk_usage(folder).free
    print(f"Download: {gib(network)} · available: {gib(free)}")
    if needed > free:
        raise ValueError(f"Insufficient space. Need at least {gib(needed)} free.")
    if input("Prepare these files? [y/N] ").strip().lower() not in ("y", "yes"):
        return False
    for target, item, source, _ in rows:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.with_name(target.name + ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            obtain(target, item, source)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("image", "tts", "stt", "audio", "video"))
    parser.add_argument("model")
    parser.add_argument("assets", type=Path)
    args = parser.parse_args()
    base = Path(setting("MODELS", "models")).expanduser().resolve()
    shared = [base / "images", base / "video", args.assets.parent / "images", args.assets.parent / "video"]
    try:
        sys.exit(0 if assist(media_files(args.task, args.model), args.assets.resolve(), shared) else 2)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
