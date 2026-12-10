#!/usr/bin/env python3
"""Choose a measured Garage 5060 profile and chat locally."""
import argparse
import curses
import os
import signal
import shutil
import subprocess
import sys
import textwrap

from chat_catalog import catalog
from grx_chat import chat, launch_config
from grx import setting


def context_size(tokens):
    return f"{tokens // 1024}K" if tokens % 1024 == 0 else str(tokens)


def picker(screen, profiles):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    highlight = curses.A_REVERSE
    try:
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_BLACK, curses.COLOR_RED)
        highlight = curses.color_pair(1) | curses.A_BOLD
    except curses.error:
        pass
    screen.keypad(True)
    selected = [0, 0, 0]
    step = 0
    while True:
        models = sorted({p["model"] for p in profiles}, key=lambda name: (not name.startswith("Qwen"), name))
        model = models[selected[0]]
        candidates = sorted((p for p in profiles if p["model"] == model),
                            key=lambda p: (p["input"], p["quant"], p["engine"]))
        contexts = sorted({p["input"] for p in candidates})
        context = contexts[selected[1]]
        choices = sorted((p for p in candidates if p["input"] == context),
                         key=lambda p: (p["quant"], p["engine"], p["path"]))
        profile = choices[selected[2]]
        labels = (models, [context_size(n) for n in contexts],
                  [f"{p['quant']}  /  {p['engine']}" for p in choices], ["Start chat"])[step]
        heading = ("Model", "Input context", "Quantization", "Launch")[step]
        index = selected[step] if step < 3 else 0
        screen.erase()
        height, width = screen.getmaxyx()
        def line(y, value, style=0):
            if 0 <= y < height and width > 2:
                screen.addnstr(y, 1, value, width - 2, style)
        usable = height >= 8 and width >= 28
        if not usable:
            line(0, "Resize to 28 x 8. Q to quit.")
        elif height < 16 or width < 46:
            line(0, f"{step+1}/4   {heading}", curses.A_BOLD)
            line(1, " / ".join([model, context_size(context), profile["quant"]][:step]))
            limit = max(1, height - 6)
            first = max(0, index - limit + 1)
            for i, label in enumerate(labels[first:first+limit], first):
                line(2+i-first, ("> " if i == index else "  ") + label,
                     highlight if i == index else 0)
            metrics = profile["metrics"]
            pp = metrics.get("prefill_tokens_per_second_p50")
            tg = metrics.get("generation_tokens_per_second_p50")
            if pp is not None and tg is not None:
                line(height-3, f"{pp:,.0f} read / {tg:.1f} gen tok/s")
            line(height-1, "↑↓ choose  Enter open  Esc back")
        else:
            line(0, "GRX   /   GARAGE 5060   /   CHAT", curses.A_BOLD)
            trail = [model, context_size(context), profile["quant"]][:step]
            line(1, "  /  ".join(trail))
            line(3, f"{step+1}/4   {heading}", curses.A_BOLD)
            # Leave space for the highlighted choice's measurements and controls.
            limit = max(1, min(len(labels), height - 14))
            first = max(0, index - limit + 1)
            for i, label in enumerate(labels[first:first+limit], first):
                line(4+i-first, ("  > " if i == index else "    ") + label,
                     highlight if i == index else 0)
            y = 5 + limit
            line(y, "RTX 5060 Ti 16 GB  /  measured medians", curses.A_BOLD)
            visible = candidates if step == 0 else choices if step == 1 else [profile]
            for p in visible:
                m = p["metrics"]
                pp, tg = m.get("prefill_tokens_per_second_p50"), m.get("generation_tokens_per_second_p50")
                pp = f"{pp:,.0f}" if pp is not None else "—"
                tg = f"{tg:.1f}" if tg is not None else "—"
                desc = f"{context_size(p['input']):>4}  {p['quant']}  {pp} read / {tg} gen tok/s"
                for part in textwrap.wrap(desc, max(1, width - 3)):
                    y += 1
                    if y < height - 3:
                        line(y, part)
            if step >= 2:
                line(y+1, profile["engine"])
                if profile["prompt_seconds"] is not None:
                    line(y+2, f"Prompt processing: {profile['prompt_seconds']:.2f} s")
            line(height-2, "Tab / arrows: select   Enter: continue")
            line(height-1, "Shift-Tab: previous option   Esc: back   Q: quit")
        screen.refresh()
        key = screen.getch()
        if key in (ord('q'), ord('Q')):
            return None
        if key in (27, curses.KEY_LEFT, curses.KEY_BACKSPACE, 127):
            if step == 0:
                return None
            step -= 1
        elif usable:
            if key in (10, 13, curses.KEY_ENTER):
                if step == 3:
                    return profile
                step += 1
            elif step < 3 and key in (9, curses.KEY_DOWN, curses.KEY_UP, curses.KEY_BTAB):
                direction = -1 if key in (curses.KEY_UP, curses.KEY_BTAB) else 1
                selected[step] = (selected[step] + direction) % len(labels)
                selected[step+1:] = [0] * (2-step)


def main():
    # Closing the dashboard's PTY must unwind chat() and release its server.
    def hang_up(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGHUP, hang_up)
    parser = argparse.ArgumentParser(prog="grx", description=__doc__)
    run = parser.add_subparsers(dest="action", required=True).add_parser("run")
    choose = run.add_subparsers(dest="task", required=True).add_parser("chat", help="open the interactive chat picker")
    choose.add_argument("--assets", help="folder containing the selected model files")
    choose.add_argument("--executable", help="path to the selected inference server")
    choose.add_argument("--client", choices=("builtin", "pi"), default="builtin")
    args = parser.parse_args()
    pi = None
    if args.client == "pi":
        pi = shutil.which(os.path.expanduser(setting("PI", "pi")))
        if not pi:
            parser.exit(2, "Install Pi: npm install -g @earendil-works/pi-coding-agent@1.8.0 "
                        "(Node 22.19+), or set GRX_PI to its executable.\n")
    if not sys.stdin.isatty() or not sys.stdout.isatty() or os.environ.get("TERM") in (None, "dumb"):
        parser.exit(2, "grx run chat needs an interactive terminal.\n")
    profiles = list(catalog())
    if not profiles:
        parser.exit(1, "No verified chat profiles found.\n")
    while True:
        profile = curses.wrapper(picker, profiles)
        if profile is None:
            return 0
        try:
            config = launch_config(profile, args.assets, args.executable, interactive=True)
            if config is None:
                continue
            chat(profile, *config, pi=pi)
            return 0
        except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
            print(f"\n{error}\nSetup: https://github.com/luciobaiocchi/garage-5060/blob/main/{profile['guide']}")
            if input("Enter to choose another profile, or Q to quit: ").strip().lower() == "q":
                return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print()
