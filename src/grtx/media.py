"""Guide a media session from model selection to the local inference worker."""
from pathlib import Path
import sys

from . import jobs, ui
from .catalog import TASKS, guide


def choose_assets(task, model, override):
    assets = jobs.assets_for(task, override)
    while True:
        try:
            jobs.check_assets(task, model, assets)
            return assets
        except ValueError as exc:
            if not ui.interactive():
                raise
            print(f"Set up {TASKS[task].models[model].split(' · ')[0]} weights")
            print(f"Model folder: {assets}")
            if assets.is_dir():
                print(exc)
            print(f"Setup guide: {guide(task, model)}")
            options = {"folder": "Choose an existing folder"}
            if task in ("tts", "stt", "image"):
                options["fetch"] = f"Download this model into {assets}"
            choice = ui.choose("Model weights", {**options, "back": "Return"})
            if choice == "back":
                return None
            if choice == "fetch":
                jobs.fetch_assets(task, model, assets)
            else:
                assets = Path(ui.field("Weights folder", path=True, directories=True)).expanduser().resolve()


def choose_runtime(task, args):
    try:
        return jobs.runtime_for(task, args)
    except ValueError:
        if task != "image" or not ui.interactive():
            raise
        print(f"Krea weights are ready. Choose your sd-cli build.\nBuild guide: {guide(task)}")
        choice = ui.choose("Image renderer", {"path": "Choose sd-cli executable", "back": "Return"})
        if choice == "back":
            return None
        args.executable = ui.field("sd-cli executable", path=True)
        return jobs.runtime_for(task, args)


def collect_inputs(task, args):
    if task in ("stt", "video") and not args.input:
        directory = args.model == "vace"
        label = "Recording" if task == "stt" else "First frame"
        args.input = ui.field("Depth frame folder" if directory else label, path=True, directories=directory)
    if task != "stt":
        if not args.prompt:
            args.prompt = ui.field("Text to read" if task == "tts" else "What should the model generate?")
        if not args.prompt.strip():
            raise ValueError("Enter a nonempty prompt.")
        if not args.output:
            args.output = ui.field("Save to", path=True, default=ui.default_output(args.model, TASKS[task].suffix))


def media(task, args):
    info = TASKS[task]
    if not args.model:
        if len(info.models) == 1:
            args.model = next(iter(info.models))
        else:
            args.model = ui.choose("Choose a model", {**info.models, "back": "Return"})
            if args.model == "back":
                return False
    if ui.interactive():
        print(info.models[args.model], file=sys.stderr)
    assets = choose_assets(task, args.model, args.assets)
    if assets is None:
        return False
    runtime = choose_runtime(task, args)
    if runtime is None:
        return False
    collect_inputs(task, args)
    print(f"Starting {info.models[args.model]}…", file=sys.stderr, flush=True)
    jobs.run_media(task, args, assets, runtime)
    return True
