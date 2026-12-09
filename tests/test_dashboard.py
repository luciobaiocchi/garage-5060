import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grtx.dashboard import Studio, TABS


class Dashboard(unittest.IsolatedAsyncioTestCase):
    async def test_switch_from_an_active_prompt_and_restore_it(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"GRTX_MODELS": folder}):
            app = Studio("image")
            async with app.run_test(size=(46, 16)) as pilot:
                self.assertEqual(app.active, "image")
                first = app.panels["image"]
                await pilot.press("ctrl+g")
                self.assertIsNone(app.active)
                await pilot.press("3")
                self.assertEqual(app.active, "tts")
                await pilot.press("f4")
                self.assertIs(app.panels[app.active], first)
                self.assertTrue(first.has_focus)
                self.assertFalse(app.panels["tts"].display)
                for key in TABS:
                    self.assertIn(TABS[key], str(app.query_one("#tabs").render()))

    async def test_home_and_direct_mode_share_the_navigation(self):
        app = Studio()
        async with app.run_test(size=(80, 24)) as pilot:
            self.assertTrue(app.query_one("#modes").has_focus)
            await pilot.press("down", "enter")
            self.assertEqual(app.active, "stt")
            await pilot.press("f1")
            self.assertEqual(app.active, "chat")
            await pilot.press("ctrl+g")
            self.assertTrue(app.query_one("#modes").has_focus)
