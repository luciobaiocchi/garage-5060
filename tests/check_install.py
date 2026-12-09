"""Smoke-test an installed distribution from outside the source tree."""
import json
from pathlib import Path
import subprocess
import sys
import sysconfig
import tempfile
import unittest

from grtx.catalog import ROOT, TASKS
from grtx.dashboard import Studio


class InstalledPackage(unittest.TestCase):
    def test_cli_and_bundled_resources(self):
        with tempfile.TemporaryDirectory() as cwd:
            launcher = Path(sysconfig.get_path("scripts")) / "grtx"
            listing = subprocess.check_output([launcher, "list"], cwd=cwd, text=True)
            for task in TASKS.values():
                for model in task.models:
                    self.assertIn(model, listing)
            self.assertTrue((ROOT / Studio.CSS_PATH).is_file())
            for resource in ("configs/images/artifacts.json", "configs/speech/artifacts.json",
                             "configs/audio/artifacts.json", "configs/video/artifacts.json",
                             "experiments/pi-blender/render-vace.sh", "scripts/wan_video.sh"):
                self.assertTrue((ROOT / resource).is_file(), resource)
            # Exercise each worker's imports without downloading weights or starting a server.
            for script in ("assist_weights.py", "phase_metrics.py", "image_smoke.py", "fetch_speech.py", "chat_picker.py", "speech.py"):
                subprocess.run([sys.executable, ROOT / "scripts" / script, "--help"],
                               cwd=cwd, check=True, stdout=subprocess.DEVNULL)
            recipes = sorted((ROOT / "configs/recommended").glob("*.json"))
            self.assertTrue(recipes)
            for recipe in recipes:
                doc = json.loads(recipe.read_text())
                for quant, group in doc["quantizations"].items():
                    objective = group["profiles"][0]["objectives"][0]
                    result = subprocess.check_output([
                        sys.executable, ROOT / "scripts/replay_recommendation.py", "show",
                        recipe, "--quant", quant, "--objective", objective], cwd=cwd)
                    self.assertEqual(json.loads(result)["model"], doc["model"])


if __name__ == "__main__":
    unittest.main()
