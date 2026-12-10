import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grx.dashboard import Studio, TABS


class Dashboard(unittest.IsolatedAsyncioTestCase):
    def test_existing_theme_is_read_until_a_grx_theme_is_saved(self):
        from grx.appearance import DARK, LIGHT, load_theme, save_theme

        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"XDG_CONFIG_HOME": folder}):
            legacy = Path(folder) / "grtx/appearance"
            legacy.parent.mkdir()
            legacy.write_text(DARK.name)
            self.assertEqual(load_theme(), DARK)
            save_theme(LIGHT)
            self.assertEqual(load_theme(), LIGHT)
            self.assertEqual(legacy.read_text(), DARK.name)

    async def test_switch_from_an_active_prompt_and_restore_it(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"GRX_MODELS": folder}):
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

    async def test_theme_follows_open_panels_and_survives_restart(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"XDG_CONFIG_HOME": folder}):
            app = Studio("image")
            async with app.run_test(size=(96, 30)) as pilot:
                image = app.panels["image"]
                await pilot.pause()
                self.assertEqual(image.size.width, 96)
                self.assertEqual(image.port.palette.background, (247, 245, 235))
                await pilot.press("f7", "down", "enter", "escape")
                self.assertIs(app.panels[app.active], image)
                self.assertEqual(image.port.palette.background, (32, 32, 25))
                self.assertEqual(str(app.screen.styles.background.hex), "#202019")
                await pilot.press("f1")
                self.assertEqual(app.panels["chat"].port.palette.background, (32, 32, 25))

            reopened = Studio("settings")
            async with reopened.run_test(size=(46, 16)) as pilot:
                self.assertEqual(reopened.theme, "garage-dark")
                await pilot.press("up", "enter", "escape")
                self.assertIsNone(reopened.active)
                self.assertEqual(reopened.theme, "garage-light")
                self.assertEqual((Path(folder) / "grx/appearance").read_text().strip(), "garage-light")
