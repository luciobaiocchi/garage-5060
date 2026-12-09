"""Exercise the confirmation boundary, local reuse and retry paths without a GPU."""
from contextlib import redirect_stdout
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import assist_weights as weights


class AssistedWeights(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.assets = self.root / "video"
        self.data = b"some model data"
        self.item = {"bytes": len(self.data), "sha256": hashlib.sha256(self.data).hexdigest(),
                     "url": (self.root / "remote").as_uri()}
        self.files = {"model": self.item}

    def run_assist(self, answer, shared=()):
        with patch("builtins.input", return_value=answer), redirect_stdout(io.StringIO()):
            return weights.assist(self.files, self.assets, shared)

    def test_decline_writes_nothing(self):
        self.assertFalse(self.run_assist(""))
        self.assertFalse(self.assets.exists())

    def test_shared_weight_is_verified_then_linked(self):
        shared = self.root / "images"
        shared.mkdir()
        (shared / "model").write_bytes(self.data)
        self.assertTrue(self.run_assist("yes", [shared]))
        self.assertTrue((self.assets / "model").samefile(shared / "model"))

    def test_resume_and_verify_before_publishing(self):
        (self.root / "remote").write_bytes(self.data)
        self.assets.mkdir()
        (self.assets / "model.part").write_bytes(self.data[:3])
        self.assertEqual(weights.plan(self.files, self.assets, [])[0][-1], len(self.data) - 3)
        self.assertTrue(self.run_assist("y"))
        self.assertEqual((self.assets / "model").read_bytes(), self.data)

    def test_corrupt_partial_is_removed(self):
        self.assets.mkdir()
        (self.assets / "model.part").write_bytes(b"x" * len(self.data))
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.run_assist("yes")
        self.assertFalse((self.assets / "model").exists())
        self.assertFalse((self.assets / "model.part").exists())

    def test_all_media_profiles_have_complete_pins(self):
        from grtx.catalog import TASKS
        for task, spec in TASKS.items():
            if task == "chat":
                continue
            for model in spec.models:
                for name, item in weights.media_files(task, model).items():
                    with self.subTest(model=model, name=name):
                        self.assertGreater(item["bytes"], 0)
                        self.assertRegex(item["sha256"], r"^[a-f0-9]{64}$")
                        self.assertTrue(item["url"].startswith("https://"))
