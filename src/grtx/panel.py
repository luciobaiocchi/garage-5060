"""Embedded terminal lifecycle and theme handling for an inference session."""
import asyncio
import subprocess

from textual import events, on
from textual_tty import Terminal

from .ui import BACK_TO_MODES


class TaskPanel(Terminal):
    def recolor(self, theme):
        # Update the emulator palette so existing terminal cells repaint in place.
        colors = {10: theme.foreground, 11: theme.background, 12: theme.primary}
        self.feed("".join(f"\033]{slot};{color}\007" for slot, color in colors.items())
                  + f"\033]4;0;{theme.background};1;{theme.primary};7;{theme.foreground};"
                  + f"8;{theme.variables['muted-ink']}\007")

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
