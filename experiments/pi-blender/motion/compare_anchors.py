"""Measure delivery changes at generated anchor frames on the same timeline."""
import argparse
from contextlib import contextmanager
import json
import math
from pathlib import Path
import subprocess

import numpy as np


def dimensions(path):
    data = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                    "-show_entries", "stream=width,height", "-of", "json", str(path)])
    stream = json.loads(data)["streams"][0]
    return stream["width"], stream["height"]


@contextmanager
def grayscale_frames(path):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:v:0",
           "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as process:
        try:
            yield process.stdout
        except BaseException:
            process.kill()
            raise
        if process.wait():
            raise RuntimeError(f"Unable to decode {path}")


def compare(report, generated, delivered):
    positions = report["source_frames"]
    if not positions or any(b <= a for a, b in zip(positions, positions[1:])):
        raise ValueError("Source frame numbers must increase strictly.")
    size = dimensions(generated)
    if dimensions(delivered) != size:
        raise ValueError("Both inputs must have the same native dimensions.")
    pixels = math.prod(size)
    selected = set(positions)
    absolute = squared = 0
    with grayscale_frames(generated) as anchors, grayscale_frames(delivered) as film:
        for i in range(positions[0], positions[-1] + 1):
            frame = film.read(pixels)
            if len(frame) != pixels:
                raise ValueError(f"Delivered film ended before frame {i}.")
            if i in selected:
                anchor = anchors.read(pixels)
                if len(anchor) != pixels:
                    raise ValueError(f"Missing generated anchor for frame {i}.")
                diff = np.frombuffer(anchor, np.uint8).astype(np.int32) - np.frombuffer(frame, np.uint8)
                absolute += int(np.abs(diff).sum(dtype=np.int64))
                squared += int((diff * diff).sum(dtype=np.int64))
        for _ in range(report.get("tail_padding", 0)):
            if len(anchors.read(pixels)) != pixels:
                raise ValueError("Generated stream lacks its declared model-only tail.")
        if anchors.read(1) or film.read(1):
            raise ValueError("Input lengths differ from the sampling report.")
    count = len(positions) * pixels
    return {"anchors": len(positions), "mean_absolute_luma_difference_8bit": absolute / count,
            "luma_psnr_db": 10 * math.log10(255**2 * count / squared) if squared else None,
            "identical_luma": squared == 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("generated", type=Path)
    parser.add_argument("delivered", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(json.loads(args.report.read_text()), args.generated, args.delivered), indent=2))
