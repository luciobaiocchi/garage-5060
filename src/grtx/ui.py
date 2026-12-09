"""Small interactive prompts. Import the terminal library only for interactive jobs."""
import os
import sys
from pathlib import Path


# Internal exit status for a panel returning to the mode selector.
BACK_TO_MODES = 80


def interactive():
    return sys.stdin.isatty() and sys.stdout.isatty() and os.environ.get("TERM") != "dumb"


def library():
    if not interactive():
        raise ValueError("Open an interactive terminal or supply the missing options. See grtx run --help.")
    try:
        import questionary
    except ImportError as exc:
        raise ValueError("Install GRTX with its terminal dependency: python -m pip install .") from exc
    return questionary


STYLE = [("qmark", "fg:ansired bold"), ("pointer", "fg:ansired bold"),
         ("highlighted", "bold underline"), ("answer", "fg:ansired bold"), ("instruction", "fg:ansibrightblack")]


def choose(title, options):
    q = library()
    choices = [q.Choice(label, value=key) for key, label in options.items()]
    return q.select(title, choices=choices, style=q.Style(STYLE), pointer="›",
                    qmark="◆", instruction="(↑ ↓ to choose · Enter to open · Ctrl-C to exit)").unsafe_ask()


def field(title, *, path=False, default="", directories=False):
    q = library()
    prompt = q.path if path else q.text
    kwargs = {"only_directories": directories} if path else {}
    return prompt(title, default=default, qmark="›", style=q.Style(STYLE),
                  validate=lambda s: bool(s.strip()) or "Enter a value.", **kwargs).unsafe_ask()


def default_output(model, suffix):
    path = Path(f"{model}{suffix}")
    index = 1
    while path.exists():
        path = Path(f"{model}-{index}{suffix}")
        index += 1
    return str(path)
