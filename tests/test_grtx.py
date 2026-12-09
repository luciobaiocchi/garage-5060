import curses
import json
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch
import subprocess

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

class PiClient(unittest.TestCase):
    def test_selected_model_and_temporary_endpoint(self):
        from grtx_chat import pi_conversation

        def run(cmd):
            folder = Path(cmd[cmd.index("--agent-dir") + 1])
            provider = json.loads((folder / "models.json").read_text())["providers"]["garage"]
            self.assertEqual(provider["baseUrl"], "http://127.0.0.1:1234/v1")
            self.assertEqual(provider["models"][0]["contextWindow"], 131072)
            self.assertEqual(cmd[cmd.index("--model") + 1], "garage/served-model")
            self.assertIn("--no-builtin-tools", cmd)
            return subprocess.CompletedProcess(cmd, 0)

        with patch("grtx_chat.subprocess.run", side_effect=run) as launch:
            pi_conversation("pi", "http://127.0.0.1:1234", "served-model", 131072)
        cmd = launch.call_args.args[0]
        self.assertFalse(Path(cmd[cmd.index("--agent-dir") + 1]).exists())
