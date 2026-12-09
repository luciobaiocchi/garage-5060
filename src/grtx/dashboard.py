"""One full-screen workspace around the existing interactive model tools."""
import asyncio
import subprocess
import sys

from rich.style import Style
from rich.text import Text
from textual import events, on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Label, OptionList, Static
from textual.widgets.option_list import Option
from textual_tty import Terminal

from .catalog import TASKS
from .jobs import SCRIPTS
from .ui import BACK_TO_MODES

TABS = {"chat": "Chat", "stt": "STT", "tts": "TTS", "image": "Image", "video": "Video", "audio": "Sound"}


class ModeList(OptionList):
    """Digits are shortcuts only while choosing a mode, never inside a prompt."""

    def on_key(self, event: events.Key) -> None:
        if event.key in tuple("123456"):
            event.stop()
            self.app.action_mode(tuple(TABS)[int(event.key) - 1])


class TaskPanel(Terminal):
    async def on_unmount(self, event: events.Unmount):
        event.prevent_default()
        child = self.board.process
        self.board.stop_process()
        if child is not None:
            try:
                await asyncio.to_thread(child.wait, timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                await asyncio.to_thread(child.wait)

    def render_line(self, y):
        # The PTY may briefly be smaller than its widget during a resize.
        # Style its padding too, including when Textual applies NO_COLOR.
        return super().render_line(y).apply_style(self.rich_style)

    @on(Terminal.ProcessExited)
    def finished(self, event: Terminal.ProcessExited):
        if event.exit_code == BACK_TO_MODES:
            self.app.call_later(self.app.close_panel, self)
            return
        self.add_class("finished")
        self.app.update_chrome()

    def on_key(self, event: events.Key):
        if event.key == "enter" and self.has_class("finished"):
            event.stop()
            event.prevent_default()
            self.app.call_later(self.app.restart, self)


class Studio(App):
    CSS_PATH = "dashboard.tcss"
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [
        Binding("ctrl+g", "home", "Modes", priority=True),
        Binding("ctrl+q", "quit", "Quit", priority=True),
        *(Binding(f"f{i}", f"mode('{mode}')", title, priority=True)
          for i, (mode, title) in enumerate(TABS.items(), 1)),
    ]

    def __init__(self, initial=None, options=()):
        super().__init__()
        self.initial = initial
        self.options = list(options)
        self.active = None
        self.panels = {}

    def compose(self) -> ComposeResult:
        with Horizontal(id="masthead"):
            yield Static("GARAGE 5060", id="brand")
            tabs = Static(id="tabs", markup=False)
            tabs.auto_links = False  # Keep the active and open tab colours on clickable labels.
            yield tabs
        with Container(id="workspace"):
            with Vertical(id="chooser"):
                yield Label("Choose a mode", id="title")
                yield ModeList(*(Option(f"{i}   {TASKS[key].title}", id=key)
                                 for i, key in enumerate(TABS, 1)), id="modes")
        with Horizontal(id="status"):
            yield Static(id="keys", markup=False)
            yield Static("RTX 5060 Ti · 16 GB", id="hardware")

    def on_mount(self):
        self.action_home()
        if self.initial:
            self.action_mode(self.initial)

    def on_resize(self, event: events.Resize):
        self.set_class(event.size.width < 70, "compact")
        self.set_class(event.size.height < 20, "short")
        if self.is_mounted:
            self.update_chrome()

    def update_chrome(self):
        nav = Text()
        for i, (mode, label) in enumerate(TABS.items(), 1):
            active = mode == self.active
            name = label if self.size.width >= 42 else label[:2]
            style = Style(color="#f7f5eb" if active else "#202019",
                          bgcolor="#a63e15" if active else None, bold=active,
                          underline=mode in self.panels and not active,
                          meta={"@click": f"app.mode('{mode}')"})
            nav.append(f" {i} {name} " if self.size.width >= 70 else f"{i}{name} ", style)
        self.query_one("#tabs", Static).update(nav)
        hint = "Ctrl+G modes   F1–F6 switch   Ctrl+Q quit"
        if self.active is None:
            hint = "↑ ↓ / 1–6 choose   Enter open   Ctrl+Q quit"
        elif self.panels[self.active].has_class("finished"):
            hint = "Enter rerun   Ctrl+G modes   Ctrl+Q quit"
        self.query_one("#keys", Static).update(hint)

    def action_home(self):
        self.active = None
        for panel in self.panels.values():
            panel.display = False
        self.query_one("#chooser").display = True
        self.query_one("#modes").focus()
        self.update_chrome()

    @on(OptionList.OptionSelected)
    def selected(self, event: OptionList.OptionSelected):
        self.action_mode(event.option.id)

    def action_mode(self, mode):
        self.query_one("#chooser").display = False
        for key, panel in self.panels.items():
            panel.display = key == mode
        self.active = mode
        if mode not in self.panels:
            options = self.options if mode == self.initial else []
            command = [sys.executable, str(SCRIPTS / "grtx"), "--in-panel", "run", mode, *options]
            panel = TaskPanel(command=command, name=mode)
            self.panels[mode] = panel
            self.query_one("#workspace").mount(panel)
        self.panels[mode].focus()
        self.update_chrome()

    async def close_panel(self, panel):
        if self.active == panel.name:
            self.action_home()
        self.panels.pop(panel.name, None)
        await panel.remove()

    async def restart(self, panel):
        mode = panel.name
        if self.active == mode and self.panels.get(mode) is panel:
            await panel.remove()
            del self.panels[mode]
            self.action_mode(mode)
