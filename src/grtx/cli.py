"""Run a local Garage 5060 model."""
import argparse
import os
import shutil
from pathlib import Path
import subprocess
import sys

from . import jobs, ui
from .catalog import TASKS, guide


def parser():
    cli = argparse.ArgumentParser(prog="grtx", description=__doc__)
    actions = cli.add_subparsers(dest="action")
    actions.add_parser("list", help="show tasks and models")
    run = actions.add_parser("run", help="choose a task or open one directly")
    tasks = run.add_subparsers(dest="task")
    tasks.add_parser("settings", help="choose the terminal appearance")
    for key, task in TASKS.items():
        cmd = tasks.add_parser(key, help=task.title, description=task.title)
        cmd.add_argument("--assets", help="folder containing the weights for this task")
        if key in ("chat", "image", "video"):
            cmd.add_argument("--executable", help="inference executable")
        else:
            cmd.add_argument("--python", help="Python from the prepared inference environment")
        if key == "chat":
            cmd.add_argument("--client", choices=("builtin", "pi"), help="terminal chat interface")
            continue
        cmd.add_argument("--model", choices=task.models)
        if key in ("stt", "video"):
            cmd.add_argument("--input", help="input recording, still or VACE depth directory")
        if key != "stt":
            cmd.add_argument("--text" if key == "tts" else "--prompt", dest="prompt")
            cmd.add_argument("--output", help=f"new {task.suffix} file")
    return cli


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
    assets = jobs.assets_for(task, args.assets)
    while True:
        try:
            jobs.check_assets(task, args.model, assets)
            break
        except ValueError as exc:
            if not ui.interactive():
                raise
            print(f"Set up {info.models[args.model].split(' · ')[0]} weights")
            print(f"Model folder: {assets}")
            if assets.is_dir():
                print(exc)
            print(f"Setup guide: {guide(task, args.model)}")
            options = {"folder": "Choose an existing folder"}
            if task in ("tts", "stt", "image"):
                options["fetch"] = f"Download this model into {assets}"
            choice = ui.choose("Model weights", {**options, "back": "Return"})
            if choice == "back":
                return False
            if choice == "fetch":
                jobs.fetch_assets(task, args.model, assets)
            else:
                assets = Path(ui.field("Weights folder", path=True, directories=True)).expanduser().resolve()
    try:
        runtime = jobs.runtime_for(task, args)
    except ValueError:
        if task != "image" or not ui.interactive():
            raise
        print(f"Krea weights are ready. Choose your sd-cli build.\nBuild guide: {guide(task)}")
        choice = ui.choose("Image renderer", {"path": "Choose sd-cli executable", "back": "Return"})
        if choice == "back":
            return False
        args.executable = ui.field("sd-cli executable", path=True)
        runtime = jobs.runtime_for(task, args)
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
            args.output = ui.field("Save to", path=True, default=ui.default_output(args.model, info.suffix))
    print(f"Starting {info.models[args.model]}…", file=sys.stderr, flush=True)
    jobs.run_media(task, args, assets, runtime)


def launch(task, args, *, in_panel=False):
    if task == "chat":
        cmd = [sys.executable, jobs.SCRIPTS / "chat_picker.py", "run", "chat"]
        client = args.client
        if not client and ui.interactive() and shutil.which(os.path.expanduser(os.environ.get("GRTX_PI", "pi"))):
            client = ui.choose("Chat interface", {"builtin": "Garage chat", "pi": "Pi terminal", "back": "Return"})
            if client == "back":
                return ui.BACK_TO_MODES if in_panel else 0
        if client:
            cmd.extend(["--client", client])
        if args.assets:
            cmd.extend(["--assets", args.assets])
        if args.executable:
            cmd.extend(["--executable", args.executable])
        if in_panel:
            os.execv(sys.executable, cmd)
        return subprocess.run(cmd).returncode
    try:
        if media(task, args) is False and in_panel:
            return ui.BACK_TO_MODES
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        reason = f"Inference process exited with status {exc.returncode}." if isinstance(exc, subprocess.CalledProcessError) else str(exc)
        print(f"{reason}\nSetup: {guide(task, args.model)}", file=sys.stderr)
        return 1
    return 0


def main(argv=None):
    cli = parser()
    argv = list(sys.argv[1:] if argv is None else argv)
    in_panel = argv[:1] == ["--in-panel"]
    if in_panel:
        argv = argv[1:]
        # Our embedded terminal supports the xterm palette and key sequences.
        os.environ["TERM"] = "xterm-256color"
    args = cli.parse_args(argv)
    if args.action == "list":
        for key, task in TASKS.items():
            print(f"{key:6}  {task.title}")
            for model, label in task.models.items():
                print(f"        {model:14} {label}")
        return 0
    try:
        task = getattr(args, "task", None)
        if in_panel or not ui.interactive():
            if task == "settings":
                cli.exit(2, "Open Settings in an interactive terminal.\n")
            if task:
                return launch(task, args, in_panel=in_panel)
            cli.print_help()
            return 2
        from .dashboard import Studio
        Studio(task, argv[2:]).run()
        return 0
    except (KeyboardInterrupt, EOFError):
        print()
        return 130
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
