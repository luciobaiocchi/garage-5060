"""Run the Blender-to-video depth handoff with a tiny synthetic frame sequence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TIMELINE = Path(__file__).resolve().parents[1] / "experiments/pi-blender/motion/timeline.py"


class DepthControls(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "controls"
        for index in (2, 4, 7):
            (self.root / f"frame_{index:04d}.png").write_bytes(bytes([index]))

    def run_controls(self, indices, padding=0):
        report = self.root / "report.json"
        report.write_text(json.dumps({"source_frames": indices, "tail_padding": padding}))
        return subprocess.run([sys.executable, TIMELINE, "controls", report, self.root, self.output],
                              capture_output=True, text=True)

    def test_sparse_controls_retain_order_and_pad_with_the_last_frame(self):
        result = self.run_controls([2, 4, 7], padding=2)
        self.assertEqual(result.returncode, 0, result.stderr)
        frames = sorted(self.output.iterdir())
        self.assertEqual([frame.name for frame in frames], [f"frame_{i:04d}.png" for i in range(5)])
        self.assertEqual([frame.read_bytes()[0] for frame in frames], [2, 4, 7, 7, 7])

    def test_invalid_or_missing_source_does_not_publish_partial_controls(self):
        for indices in ([], [4, 2], [4, 4], [2, 8]):
            with self.subTest(indices=indices):
                self.assertNotEqual(self.run_controls(indices).returncode, 0)
                self.assertFalse(self.output.exists())
