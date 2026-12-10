import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from grx import jobs  # noqa: E402 (checkout scripts)


class MediaCommands(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.output = self.folder / "result"
        self.engine = self.folder / "worker"
        self.engine.write_text("""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
with open(os.environ["CALLS"], "a") as out:
    print(json.dumps(args), file=out)
if os.environ.get("FAIL"):
    sys.exit(7)
if "-o" in args:
    Path(args[args.index("-o") + 1]).write_bytes(b"engine output")
elif Path(sys.argv[0]).name == "ffmpeg" or "tts" in args or "river_ambience.py" in args[0]:
    Path(args[-1] if "--seed" not in args else args[2]).write_bytes(b"audio or video")
""")
        self.engine.chmod(0o755)
        (self.folder / "ffmpeg").symlink_to(self.engine)
        self.calls = self.folder / "calls"
        env = patch.dict(os.environ, {"CALLS": str(self.calls), "PATH": f"{self.folder}:{os.environ['PATH']}"})
        env.start()
        self.addCleanup(env.stop)

    def cli(self, *args):
        return subprocess.run([sys.executable, ROOT / "scripts/grx", "run", *args],
                              cwd=self.folder, capture_output=True, text=True)

    def test_grx_model_path_takes_precedence_over_the_old_setting(self):
        with patch.dict(os.environ, {"GRTX_MODELS": str(self.folder)}, clear=True):
            self.assertEqual(jobs.assets_for("image", None), self.folder / "images")
            os.environ["GRX_MODELS"] = str(self.folder / "new")
            self.assertEqual(jobs.assets_for("image", None), self.folder / "new/images")

    def test_krea_uses_real_recipe_and_never_replaces_output(self):
        model = json.loads((ROOT / "configs/images/artifacts.json").read_text())["krea"]
        for item in model.values():
            (self.folder / item["name"]).write_bytes(b"fixture")
        args = ["image", "--assets", ".", "--executable", str(self.engine),
                "--prompt=--two blue cups; $HOME", "--output", "result.png"]
        result = self.cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        call = json.loads(self.calls.read_text())
        self.assertEqual(call[call.index("-p") + 1], "--two blue cups; $HOME")
        self.assertEqual(call[call.index("--steps") + 1], "8")
        self.assertNotEqual(self.cli(*args).returncode, 0)
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)
        with patch.dict(os.environ, {"FAIL": "1"}):
            self.assertNotEqual(self.cli(*args[:-1], "failed.png").returncode, 0)
        self.assertFalse((self.folder / "failed.png").exists())

    def test_video_recipes_accept_a_custom_prompt(self):
        for name in set(jobs.VACE + jobs.WAN22):
            (self.folder / name).write_bytes(b"fixture")
        for i in range(33):
            (self.folder / f"frame_{i:04d}.png").write_bytes(b"input")
        for model, first in [("wan22", "frame_0000.png"), ("vace", ".")]:
            with self.subTest(model=model):
                result = self.cli("video", "--model", model, "--input", first,
                                  "--prompt", "Rain falls", "--assets", ".", "--executable",
                                  str(self.engine), "--output", f"{model}.mp4")
                self.assertEqual(result.returncode, 0, result.stderr)
                call, ffmpeg = map(json.loads, self.calls.read_text().splitlines()[-2:])
                self.assertEqual(call[call.index("-p") + 1], "Rain falls")
                self.assertEqual(call[call.index("-n") + 1], "")
                self.assertIn("libx264", ffmpeg)
        (self.folder / "frame_0022.png").unlink()
        error = self.cli("video", "--model", "vace", "--input", ".", "--assets", ".",
                         "--executable", str(self.engine), "--prompt", "Snow", "--output", "v.mp4")
        self.assertIn("Missing depth frame", error.stderr)

    def test_speech_and_sound_use_selected_python(self):
        files = json.loads((ROOT / "configs/speech/artifacts.json").read_text())
        for group, names in files.items():
            (self.folder / group).mkdir()
            for name in names:
                (self.folder / group / name).write_bytes(b"fixture")
        for name in json.loads((ROOT / "configs/audio/artifacts.json").read_text()):
            artifact = self.folder / name
            artifact.parent.mkdir(parents=True, exist_ok=True)
            artifact.write_bytes(b"fixture")
        audio = self.folder / "voice.wav"
        audio.touch()
        for task, model, options in [
            ("tts", "kokoro", ["--text=--hello", "--output", "sarah.wav"]),
            ("stt", "whisper-int8", ["--input", str(audio)]),
            ("audio", "audioldm", ["--prompt", "Rain", "--output", "rain.wav"]),
        ]:
            with self.subTest(task=task):
                result = self.cli(task, "--model", model, "--assets", ".", "--python", str(self.engine), *options)
                self.assertEqual(result.returncode, 0, result.stderr)
                call = json.loads(self.calls.read_text().splitlines()[-1])
                self.assertIn("river_ambience.py" if task == "audio" else "speech.py", call[0])

    def test_empty_weights_are_reported_before_starting_the_engine(self):
        manifest = self.folder / "model_index.json"
        manifest.touch()
        result = self.cli("audio", "--assets", ".", "--python", str(self.engine),
                          "--prompt", "Rain", "--output", "rain.wav")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("model_index.json", result.stderr)
        self.assertFalse(self.calls.exists())
        self.assertFalse((self.folder / "rain.wav").exists())
