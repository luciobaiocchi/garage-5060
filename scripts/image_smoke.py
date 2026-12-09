"""Prepare the weights or run the fixed Garage 5060 image checks with sd-cli."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter


CONFIG = Path(__file__).resolve().parents[1] / "configs/images"
MODELS = json.loads((CONFIG / "artifacts.json").read_text())
SUITE = json.loads((CONFIG / "smoke.json").read_text())


PROFILES = {
    "flux": (4, 1, ("count", "binding", "type", "edit")),
    "qwen": (25, 3, ("count", "binding", "type", "edit")),
    "krea": (8, 1, ("count", "binding", "type", "print")),
}


def verify(path, item):
    if path.stat().st_size != item["bytes"]:
        raise ValueError(f"Unexpected size for {path}")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != item["sha256"]:
            raise ValueError(f"SHA-256 mismatch for {path}")


def fetch(args):
    import fcntl

    args.assets.mkdir(parents=True, exist_ok=True)
    for item in MODELS[args.model].values():
        path = args.assets / item["name"]
        with path.with_suffix(path.suffix + ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if path.exists():
                verify(path, item)
                continue
            partial = path.with_suffix(path.suffix + ".part")
            subprocess.run(["curl", "-fL", "--retry", "4", "-C", "-", "-o", str(partial), item["url"]], check=True)
            try:
                verify(partial, item)
            except ValueError:
                partial.unlink(missing_ok=True)
                raise
            partial.replace(path)


def render_command(executable, model, steps, cfg, prompt):
    return [executable, "--diffusion-model", model["diffusion"], "--vae", model["vae"],
               "--llm", model["encoder"], "--steps", str(steps),
               "--cfg-scale", str(cfg),
               "--sampling-method", "euler", "-W", str(SUITE["width"]), "-H", str(SUITE["height"]),
               "-s", str(SUITE["seed"]), "-p", prompt]


def generate(args):
    model = {role: str(args.assets / item["name"]) for role, item in MODELS["krea"].items()}
    steps, cfg, _ = PROFILES["krea"]
    subprocess.run([*render_command(args.executable, model, steps, cfg, args.prompt),
                    "-o", args.output], check=True)


def run(args):
    from phase_metrics import observe

    model = {role: str(args.assets / item["name"]) for role, item in MODELS[args.model].items()}
    output_dir = args.output / args.model
    output_dir.mkdir(parents=True, exist_ok=True)
    steps, cfg, cases = PROFILES[args.model]
    selected = args.case or cases
    unsupported = set(selected).difference(cases)
    if unsupported:
        raise SystemExit(f"{args.model} supports these smoke checks: {', '.join(cases)}")
    for name in selected:
        case = SUITE["cases"][name]
        output = output_dir / (name + ".png")
        cmd = render_command(args.executable, model, steps, cfg, case["prompt"])
        if "reference" in case:
            cmd.extend(["-r", str(CONFIG / case["reference"])])
            if "projector" in model:
                cmd.extend(["--llm_vision", model["projector"]])
        with TemporaryDirectory(dir=output_dir) as work:
            pending = Path(work) / "image.png"
            with observe(f"image-{args.model}-{name}", "sd-cli") as meter:
                meter.phase("request")
                start = perf_counter()
                with subprocess.Popen([*cmd, "-o", str(pending)]) as child:
                    meter.bind_pid(child.pid)
                    code = child.wait()
                elapsed = perf_counter() - start
                if code:
                    raise subprocess.CalledProcessError(code, cmd)
            with pending.open("rb") as f:
                header = f.read(24)
            if (header[:8] != b"\x89PNG\r\n\x1a\n"
                    or struct.unpack(">II", header[16:24]) != (SUITE["width"], SUITE["height"])):
                raise ValueError(f"Missing or incorrectly sized PNG for {name}")
            pending.replace(output)
        print(json.dumps({"model": args.model, "case": name, "end_to_end_s": elapsed,
                          "output": str(output), "check": case["pass"]}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=Path("models/images"))
    actions = parser.add_subparsers(dest="action", required=True)
    get = actions.add_parser("fetch")
    get.add_argument("model", choices=MODELS)
    replay = actions.add_parser("run")
    replay.add_argument("model", choices=MODELS)
    replay.add_argument("--case", choices=SUITE["cases"], action="append")
    replay.add_argument("--executable", default="sd-cli")
    replay.add_argument("--output", type=Path, default=Path("runs/image-smoke"))
    one = actions.add_parser("generate", help="render a custom prompt with the tested Krea profile")
    one.add_argument("--prompt", required=True)
    one.add_argument("--executable", default="sd-cli")
    one.add_argument("--output", required=True)
    args = parser.parse_args()
    {"fetch": fetch, "run": run, "generate": generate}[args.action](args)
