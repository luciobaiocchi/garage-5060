"""Validate the public chat recipes and their weight manifests offline."""
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from replay_recommendation import required_artifacts, select  # noqa: E402 (checkout scripts)


class ReplayProfiles(unittest.TestCase):
    def test_every_published_objective_resolves_with_pinned_artifacts(self):
        for path in (ROOT / "configs/recommended").glob("*.json"):
            recipe = json.loads(path.read_text())
            for quant, group in recipe["quantizations"].items():
                for profile in group["profiles"]:
                    for objective in profile["objectives"]:
                        with self.subTest(recipe=path.name, quant=quant, objective=objective):
                            self.assertIs(select(recipe, quant, objective), profile)
                            weights = required_artifacts(profile["configuration"], recipe["artifacts"])
                            self.assertTrue(weights)
                            for metadata in weights.values():
                                self.assertIsNotNone(re.fullmatch(r"[a-f0-9]{64}", metadata["sha256"]))

    def test_sharded_model_requires_every_shard_before_launch(self):
        names = [f"qwen-{n:05}-of-00003.gguf" for n in (1, 2, 3)]
        config = {"engine": "llama", "args": ["-m", names[0]]}
        files = dict.fromkeys(names, {})
        self.assertEqual(list(required_artifacts(config, files)), names)
        del files[names[1]]
        with self.assertRaisesRegex(ValueError, names[1]):
            required_artifacts(config, files)
