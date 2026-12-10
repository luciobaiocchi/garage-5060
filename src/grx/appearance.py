"""Garage palettes and the user's saved terminal appearance."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from textual.theme import Theme


LIGHT = Theme(name="garage-light", dark=False, background="#f7f5eb", foreground="#202019",
              primary="#a63e15", variables={"muted-ink": "#585952", "rule": "#cecfc5"})
DARK = Theme(name="garage-dark", dark=True, background="#202019", foreground="#f7f5eb",
             primary="#ffa879", variables={"muted-ink": "#bfbdad", "rule": "#58594c"})
THEMES = {theme.name: theme for theme in (LIGHT, DARK)}


def preference_file():
    root = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(root) / "grx" / "appearance"


def load_theme():
    path = preference_file()
    if not path.exists():
        path = path.parents[1] / "grtx" / "appearance"
    try:
        return THEMES.get(path.read_text().strip(), LIGHT)
    except (OSError, UnicodeError):
        return LIGHT


def save_theme(theme):
    path = preference_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as pending:
        temp = Path(pending.name)
        try:
            pending.write(theme.name + "\n")
            pending.flush()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
