"""Measure large palette and exposure changes relative to a director's colour reference."""
import argparse
import colorsys
import json
from pathlib import Path
import subprocess
import sys


def run(program, *args):
    return subprocess.check_output([program, *map(str, args)], timeout=45)


def features(path, time):
    raw = run("ffmpeg", "-nostdin", "-v", "error", "-ss", f"{time:.6f}", "-i", path,
              "-map", "0:v:0", "-frames:v", "1", "-vf", "scale=96:64:flags=area",
              "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
    pixels = 96 * 64
    if len(raw) != pixels * 3:
        raise ValueError(f"No complete video frame at {time:.3f} s")
    dark = 0
    hues = [0] * 12
    for r, g, b in zip(raw[0::3], raw[1::3], raw[2::3]):
        dark += (.2126*r + .7152*g + .0722*b) < 23
        h, s, v = colorsys.rgb_to_hsv(r/255, g/255, b/255)
        if s >= .55 and v >= .20:
            hues[int(h*12) % 12] += 1
    return dark / pixels, [value / pixels for value in hues]


def review(video, reference):
    if reference is None:
        return {"status": "needs_reference", "reason": "Supply a colour still representative of the intended look."}
    probe = json.loads(run("ffprobe", "-v", "error", "-select_streams", "v:0",
                           "-show_packets", "-show_entries", "packet=pts_time", "-of", "json", video))
    times = sorted({float(p["pts_time"]) for p in probe.get("packets", []) if "pts_time" in p})
    if not times:
        raise ValueError("The clip has no timestamped video packets.")
    ref_dark, ref_hues = features(reference, 0)
    samples = []
    indices = sorted({round((len(times) - 1) * fraction) for fraction in (0, .25, .5, .75, .95)})
    for index in indices:
        time = times[index] - times[0]
        dark, hues = features(video, max(0, time - .000001))
        # Compare adjacent hue bins so small shifts around a bin edge stay together.
        gains = [sum((hues[j] - ref_hues[j]) for j in (i, (i+1) % 12)) for i in range(12)]
        dominant = max(range(12), key=gains.__getitem__)
        flags = []
        if dark - ref_dark >= .30:
            flags.append("excess_shadows")
        if ref_dark - dark >= .30:
            flags.append("loss_of_shadows")
        if gains[dominant] >= .30:
            flags.append("new_saturated_colour")
        samples.append({"seconds": round(time, 3), "dark_fraction": round(dark, 3),
                        "saturated_hue_range_start_deg": dominant*30,
                        "excess_fraction_in_60deg_band": round(gains[dominant], 3), "flags": flags})
    return {"status": "review" if any(s["flags"] for s in samples) else "no_alert",
            "reference_dark_fraction": round(ref_dark, 3), "samples": samples}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--gate", action="store_true", help="Exit 3 on an alert or missing reference.")
    args = parser.parse_args()
    result = review(args.video, args.reference)
    print(json.dumps(result, indent=2))
    if args.gate and result["status"] != "no_alert":
        sys.exit(3)
