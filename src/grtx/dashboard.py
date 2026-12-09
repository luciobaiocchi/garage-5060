"""One full-screen workspace around the existing interactive model tools."""
import sys

from rich.style import Style
from rich.text import Text
from textual import events, on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Label, OptionList, Static
from textual.widgets.option_list import Option

from .appearance import THEMES, load_theme, save_theme
from .catalog import TASKS
from .jobs import SCRIPTS
from .panel import TaskPanel

TABS = {key: task.tab for key, task in TASKS.items()} | {"settings": "Settings"}


class ModeList(OptionList):
    """Digits are shortcuts only while choosing a mode, never inside a prompt."""

    def on_key(self, event: events.Key) -> None:
        if event.key in {str(i) for i in range(1, len(TABS) + 1)}:
            event.stop()
            self.app.action_mode(tuple(TABS)[int(event.key) - 1])


class ThemeList(OptionList):
    BINDINGS = [("escape", "app.leave_settings", "Back")]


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
        for theme in THEMES.values():
            self.register_theme(theme)
        self.theme = load_theme().name
        self.initial = initial
        self.options = list(options)
        self.active = None
        self.panels = {}
        self.settings_origin = None

    def compose(self) -> ComposeResult:
        with Horizontal(id="masthead"):
            yield Static("GARAGE 5060", id="brand")
            tabs = Static(id="tabs", markup=False)
            tabs.auto_links = False  # Keep the active and open tab colours on clickable labels.
            yield tabs
        with Container(id="workspace"):
            with Vertical(id="chooser"):
                yield Label("Choose a mode", id="title")
                yield ModeList(*(Option(f"{i}   {TASKS[key].title if key in TASKS else label}", id=key)
                                 for i, (key, label) in enumerate(TABS.items(), 1)), id="modes")
            with Vertical(id="settings"):
                yield Label("Settings", classes="heading")
                yield Label("Appearance", id="appearance-label")
                yield ThemeList(id="themes")
        with Horizontal(id="status"):
            yield Static(id="keys", markup=False)
            yield Static("RTX 5060 Ti · 16 GB", id="hardware")

    def on_mount(self):
        self.update_theme_choices()
        self.action_home()
        if self.initial:
            self.action_mode(self.initial)

    def on_resize(self, event: events.Resize):
        self.set_class(event.size.width < 70, "compact")
        self.set_class(event.size.height < 20, "short")
        self.set_class(event.size.height >= 29, "roomy")
        if self.is_mounted:
            self.update_chrome()

    def update_chrome(self):
        theme = self.current_theme
        nav = Text()
        compact = self.size.width < 70
        for i, (mode, label) in enumerate(TABS.items(), 1):
            active = mode == self.active
            name = label if self.size.width >= 46 else label[:2]
            style = Style(color=theme.background if active else theme.foreground,
                          bgcolor=theme.primary if active else None, bold=active,
                          underline=mode in self.panels and not active,
                          meta={"@click": f"app.mode('{mode}')"})
            text = f"{i}{name}" if compact else f" {i} {name} "
            if i > 1:
                nav.append(" " if compact or self.size.width >= 90 else "")
            nav.append(text, style)
        self.query_one("#tabs", Static).update(nav)
        hint = f"Ctrl+G modes   F1–F{len(TABS)} switch   Ctrl+Q quit"
        if self.active is None:
            hint = f"↑ ↓ / 1–{len(TABS)} choose   Enter open   Ctrl+Q quit"
        elif self.active == "settings":
            hint = "↑ ↓ theme   Enter apply   Esc back"
        elif self.panels[self.active].has_class("finished"):
            hint = "Enter rerun   Ctrl+G modes   Ctrl+Q quit"
        self.query_one("#keys", Static).update(hint)

    def action_home(self):
        self.active = None
        for panel in self.panels.values():
            panel.display = False
        self.query_one("#settings").display = False
        self.query_one("#chooser").display = True
        self.query_one("#modes").focus()
        self.update_chrome()

    def update_theme_choices(self):
        picker = self.query_one("#themes", OptionList)
        picker.clear_options()
        for key, label in (("garage-light", "Light · Paper"), ("garage-dark", "Dark · Ink")):
            marker = "●" if key == self.theme else "○"
            picker.add_option(Option(f"{marker}   {label}", id=key))
        picker.highlighted = list(THEMES).index(self.theme)

    @on(OptionList.OptionSelected, "#themes")
    def select_theme(self, event: OptionList.OptionSelected):
        theme = THEMES[event.option.id]
        self.theme = theme.name
        for panel in self.panels.values():
            panel.recolor(theme)
        self.update_theme_choices()
        self.update_chrome()
        try:
            save_theme(theme)
        except OSError:
            self.notify("Theme applied for this session. Could not save the preference.", severity="warning")

    @on(OptionList.OptionSelected, "#modes")
    def selected(self, event: OptionList.OptionSelected):
        self.action_mode(event.option.id)

    def action_leave_settings(self):
        if self.settings_origin:
            self.action_mode(self.settings_origin)
        else:
            self.action_home()

    def action_mode(self, mode):
        if mode == "settings" and self.active != "settings":
            self.settings_origin = self.active
        self.query_one("#chooser").display = False
        for key, panel in self.panels.items():
            panel.display = key == mode
        self.active = mode
        self.query_one("#settings").display = mode == "settings"
        if mode == "settings":
            self.query_one("#themes").focus()
            self.update_chrome()
            return
        if mode not in self.panels:
            options = self.options if mode == self.initial else []
            command = [sys.executable, str(SCRIPTS / "grtx"), "--in-panel", "run", mode, *options]
            panel = TaskPanel(command=command, name=mode)
            panel.recolor(self.current_theme)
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
