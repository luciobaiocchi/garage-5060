"""Exercise both weight downloaders without a network or model weights."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fetch_speech
import image_smoke


class WeightDownloads(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.assets = Path(temporary.name)
        self.payload = b"model weights"
        self.artifact = {"name": "weights.bin", "url": "https://example.invalid/weights",
                         "bytes": len(self.payload), "sha256": hashlib.sha256(self.payload).hexdigest()}
        self.image = SimpleNamespace(assets=self.assets, model="test")

    def test_speech_rejects_bad_digest_then_reuses_verified_download(self):
        destination = self.assets / "test/weights.bin"
        def download(cmd, check):
            Path(cmd[cmd.index("-o") + 1]).write_bytes(self.payload)

        with patch.dict(fetch_speech.SOURCES, {"test": {"weights.bin": self.artifact}}), \
             patch.object(subprocess, "run", side_effect=download) as curl:
            with patch.dict(self.artifact, {"sha256": "0" * 64}), self.assertRaisesRegex(ValueError, "SHA-256"):
                fetch_speech.fetch("test", self.assets)
            self.assertEqual(list(destination.parent.iterdir()), [])
            fetch_speech.fetch("test", self.assets)
            fetch_speech.fetch("test", self.assets)
            self.assertEqual(curl.call_count, 2)
            self.assertEqual(destination.read_bytes(), self.payload)

    def test_image_resumes_interrupted_download_and_replaces_empty_target(self):
        target = self.assets / "weights.bin"
        target.touch()
        partial = self.assets / "weights.bin.part"
        def download(cmd, check):
            self.assertIn("-C", cmd)
            if not partial.exists():
                partial.write_bytes(self.payload[:2])
                raise subprocess.CalledProcessError(18, cmd)
            self.assertEqual(partial.read_bytes(), self.payload[:2])
            partial.write_bytes(self.payload)

        with patch.dict(image_smoke.MODELS, {"test": {"diffusion": self.artifact}}), \
             patch.object(subprocess, "run", side_effect=download) as curl:
            with self.assertRaises(subprocess.CalledProcessError):
                image_smoke.fetch(self.image)
            self.assertEqual(target.read_bytes(), b"")
            image_smoke.fetch(self.image)
            image_smoke.fetch(self.image)
            self.assertEqual(curl.call_count, 2)
            self.assertFalse(partial.exists())
            self.assertEqual(target.read_bytes(), self.payload)
