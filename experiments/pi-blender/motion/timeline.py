"""Prepare indexed depth controls or restore an irregularly sampled take to its shot timeline."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import tempfile


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", *map(str, args)], check=True)


def controls(indices, source, out):
    paths = [(source / f"frame_{frame:04d}.png").resolve(strict=True) for frame in indices]
    out.mkdir(parents=True, exist_ok=False)
    for i, path in enumerate(paths):
        (out / f"frame_{i:04d}.png").symlink_to(path)


def retime(indices, fps, source, out, tail_padding=0):
    if out.exists():
        raise FileExistsError(out)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ffmpeg("-i", source, "-map", "0:v:0", "-fps_mode", "passthrough", "-pix_fmt", "rgb24",
               "-start_number", 0, root / "source-%06d.png")
        frames = sorted(root.glob("source-*.png"))
        if len(frames) != len(indices) + tail_padding:
            raise ValueError(f"{len(frames)} generated frames for {len(indices)} positions and {tail_padding} padded frames")
        frames = frames[:len(indices)]
        for i, frame in enumerate(indices):
            (root / f"out-{frame-indices[0]:06d}.png").symlink_to(frames[i])
        for i, (start, end) in enumerate(zip(indices, indices[1:])):
            gap = end-start
            if gap == 1:
                continue
            with tempfile.TemporaryDirectory(dir=root) as scratch:
                pair = Path(scratch)
                for k, index in enumerate((max(0, i-1), i, i+1, min(len(frames)-1, i+2))):
                    (pair / f"in-{k}.png").symlink_to(frames[index])
                # Keep the actual anchor images. Synthesize only the missing inner frames.
                filt = (f"settb=1/({fps}),setpts={gap}*N,"
                        f"minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,"
                        f"trim=start_frame={gap+1}:end_frame={2*gap},setpts=PTS-STARTPTS")
                ffmpeg("-framerate", fps, "-i", pair / "in-%d.png", "-vf", filt, "-fps_mode", "passthrough",
                       "-start_number", start-indices[0]+1, root / "out-%06d.png")
        count = indices[-1] - indices[0] + 1
        if len(list(root.glob("out-*.png"))) != count:
            raise ValueError("Incomplete restored timeline")
        ffmpeg("-framerate", fps, "-i", root / "out-%06d.png", "-frames:v", count, "-an",
               "-c:v", "libx264", "-crf", 18, "-pix_fmt", "yuv420p", "-movflags", "+faststart", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("controls", "retime"))
    parser.add_argument("report", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text())
    indices = report["source_frames"]
    if not indices or any(b <= a for a, b in zip(indices, indices[1:])):
        parser.error("Source positions must increase strictly.")
    if args.operation == "controls":
        controls(indices + [indices[-1]] * report.get("tail_padding", 0), args.source, args.out)
    else:
        retime(indices, Fraction(str(report["fps"])).limit_denominator(100000), args.source, args.out, report.get("tail_padding", 0))
