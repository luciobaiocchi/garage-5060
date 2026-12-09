import curses
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
grtx = runpy.run_path(str(SCRIPTS / "chat_picker.py"))


class Screen:
    def __init__(self, keys):
        self.keys = iter(keys)
        self.frames = []

    def getmaxyx(self):
        return 24, 80

    def erase(self):
        self.frames.append([])

    def addnstr(self, y, x, text, n, style):
        self.frames[-1].append(text)

    def keypad(self, enabled):
        pass

    def refresh(self):
        pass

    def getch(self):
        return next(self.keys)


class ProfilePicker(unittest.TestCase):
    def choose(self, keys):
        screen = Screen(keys)
        with patch.object(curses, "curs_set"):
            result = grtx["picker"](screen, list(grtx["catalog"]()))
        return result, screen.frames

    def test_change_context_and_quant(self):
        result, frames = self.choose([10, 9, 10, 9, 10, 10])
        self.assertEqual((result["input"], result["quant"]), (131072, "UD-IQ4_XS"))
        self.assertTrue(any("28.6 gen tok/s" in line for line in frames[-1]))
        self.assertFalse(any("177.4 gen tok/s" in line for line in frames[-1]))

    def test_change_model_after_selecting_128k(self):
        result, _ = self.choose([10, 9, 27, 9, 10, 10, 10, 10])
        self.assertEqual((result["model_id"], result["input"]), ("inkling", 32768))

    def test_quit_from_review(self):
        result, _ = self.choose([10, 10, 10, ord("q")])
        self.assertIsNone(result)
