"""Validate local assets and run the existing inference recipes as subprocesses."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from .catalog import ROOT, TASKS

SCRIPTS = ROOT / "scripts"
ENCODER = "umt5-xxl-encoder-Q4_K_M.gguf"
WAN22 = ("Wan2.2-TI2V-5B-Q5_K_M.gguf", ENCODER, "wan2.2_vae.safetensors")
VACE = ("wan2.1-v3-vace-1.3b-q8_0.gguf", ENCODER, "wan_2.1_vae.safetensors")


def assets_for(task, override):
    base = Path(os.environ.get("GRTX_MODELS", "models")).expanduser()
    return Path(override or base / TASKS[task].directory).expanduser().resolve()


def speech_group(model):
    # Both Whisper compute types load the same files.
    return "whisper" if model == "whisper-int8" else model


def check_assets(task, model, assets):
    if task in ("tts", "stt"):
        group = speech_group(model)
        catalog = json.loads((ROOT / "configs/speech/artifacts.json").read_text())
        required = [Path(group) / name for name in catalog[group]]
    elif task == "image":
        catalog = json.loads((ROOT / "configs/images/artifacts.json").read_text())
        required = [item["name"] for item in catalog[model].values()]
    elif task == "video":
        required = VACE if model == "vace" else WAN22
    else:
        required = ["model_index.json"]
    missing = []
    for name in required:
        path = assets / name
        if not path.is_file() or path.stat().st_size == 0:
            missing.append(str(name))
    if missing:
        raise ValueError(f"Missing or empty in {assets}: {', '.join(missing)}. Use --assets to choose a folder.")


def fetch_assets(task, model, assets):
    if task == "image":
        cmd = [SCRIPTS / "image_smoke.py", "--assets", assets, "fetch", model]
    else:
        group = speech_group(model)
        cmd = [SCRIPTS / "fetch_speech.py", "--assets", assets, group]
    subprocess.run([sys.executable, *cmd], check=True)


def executable(value):
    resolved = shutil.which(os.path.expanduser(value))
    if not resolved:
        raise ValueError(f"Cannot find executable {value}.")
    return str(Path(resolved).absolute())


def runtime_for(task, args):
    if task in ("image", "video"):
        if task == "video":
            executable("ffmpeg")
        local_build = Path("runs/stable-diffusion.cpp/build/bin/sd-cli")
        default = str(local_build) if local_build.is_file() else "sd-cli"
        return executable(args.executable or os.environ.get("GRTX_SD_CLI", default))
    env_key = "GRTX_AUDIO_PYTHON" if task == "audio" else "GRTX_SPEECH_PYTHON"
    # A pipx install and the selected inference environment are independent.
    return executable(args.python or os.environ.get(env_key) or "python3")


def run_worker(task, args, assets, runtime, output=None):
    env = os.environ.copy()
    if task in ("stt", "tts"):
        cmd = [runtime, SCRIPTS / "speech.py", "--assets", assets, task, "--engine", args.model, "--"]
        cmd.extend([args.input] if task == "stt" else [args.prompt, output])
    elif task == "audio":
        cmd = [runtime, SCRIPTS / "river_ambience.py", assets, output, "--seed", "5063",
               f"--prompt={args.prompt}"]
    elif task == "image":
        cmd = [sys.executable, SCRIPTS / "image_smoke.py", "--assets", assets, "generate",
               "--executable", runtime, f"--prompt={args.prompt}", "--output", output]
    else:
        env.update(GRTX_VIDEO_PROMPT=args.prompt, GRTX_VIDEO_NEGATIVE="")
        if args.model == "vace":
            cmd = ["bash", ROOT / "experiments/pi-blender/render-vace.sh", runtime,
                   *(assets / name for name in VACE), args.input, output]
        else:
            env["GARAGE_WAN_FIRST_FRAME"] = str(args.input)
            cmd = ["bash", SCRIPTS / "wan_video.sh", assets, runtime, output]
    subprocess.run(cmd, check=True, env=env)


def run_media(task, args, assets, runtime):
    if task in ("video", "stt"):
        args.input = Path(args.input).expanduser().resolve()
        if args.model == "vace":
            for i in range(33):
                frame = args.input / f"frame_{i:04d}.png"
                if not frame.is_file() or not frame.stat().st_size:
                    raise ValueError(f"Missing depth frame: {frame}")
        elif not args.input.is_file():
            raise ValueError(f"Input file not found: {args.input}")
    if task == "stt":
        run_worker(task, args, assets, runtime)
        return
    target = Path(args.output).expanduser().absolute()
    if target.suffix.lower() != TASKS[task].suffix:
        raise ValueError(f"Choose an output ending in {TASKS[task].suffix}.")
    if target.exists():
        raise ValueError(f"File already exists: {target}. Choose a new output name.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as temp:
        result = Path(temp) / target.name
        run_worker(task, args, assets, runtime, result)
        if not result.is_file() or not result.stat().st_size:
            raise ValueError("The engine finished without producing an output file.")
        os.link(result, target)
    print(f"Saved {target}")
