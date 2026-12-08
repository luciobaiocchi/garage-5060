"""Export a half-speed, synchronized crop around a measured Blender event."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("report", type=Path)
parser.add_argument("before", type=Path)
parser.add_argument("after", type=Path)
parser.add_argument("out", type=Path)
window = parser.add_mutually_exclusive_group()
window.add_argument("--event", help="Measured event type (defaults to occlusion).")
window.add_argument("--frames", type=int, nargs=2, metavar=("FIRST", "LAST"),
                    help="Inspect this inclusive scene-frame interval instead of an event and its margins.")
parser.add_argument("--index", type=int, default=0)
args = parser.parse_args()
r = json.loads(args.report.read_text())
samples = r["samples"]
first = samples[0]["frame"]
if args.frames is not None:
    start, end = args.frames
    if not first <= start <= end <= samples[-1]["frame"]:
        parser.error("Choose an interval inside the measured scene timeline.")
else:
    events = r["events"].get(args.event or "occlusion", [])
    if not 0 <= args.index < len(events):
        parser.error("No measured event at this index.")
    start, end = events[args.index]
    pad = r["thresholds"]["padding"]
    start, end = max(first, start-pad), min(samples[-1]["frame"], end+pad)
boxes = [s["subject_box"] for s in samples if start <= s["frame"] <= end and s["subject_box"]]
if not boxes:
    parser.error("The subject has no visible camera projection in this interval.")
width,height = r["size"]
x0,y0 = min(b[0] for b in boxes),min(b[1] for b in boxes)
x1,y1 = max(b[2] for b in boxes),max(b[3] for b in boxes)
margin = max(8, round(.35*max(x1-x0,y1-y0)))
left,top = max(0,x0-margin)//2*2,max(0,y0-margin)//2*2
w,h = (min(width,x1+margin)-left)//2*2,(min(height,y1+margin)-top)//2*2
fps = Fraction(str(r["fps"])).limit_denominator(100000)
inputs = [args.report.parent/"masks.mkv",args.before,args.after]
for path in inputs:
    metadata = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
        "-show_entries", "stream=avg_frame_rate,nb_read_packets", "-of", "json", str(path),
    ]))["streams"][0]
    if int(metadata["nb_read_packets"]) != len(samples) or abs(float(Fraction(metadata["avg_frame_rate"])-fps)) > .001:
        parser.error(f"{path} does not match the measured timeline.")
filters = []
for i, title in enumerate(("Blender visibility","Earlier take","Candidate take")):
    filters.append(f"[{i}:v]trim=start_frame={start-first}:end_frame={end-first+1},settb=1/({fps}),setpts=2*N,"
                   f"scale={width}:{height},crop={w}:{h}:{left}:{top},scale=320:-2,setsar=1,"
                   f"pad=iw:ih+32:0:32:color=0x171915,drawtext=text='{title}':fontsize=18:fontcolor=white:x=8:y=5[p{i}]")
filters.append("[p0][p1][p2]hstack=inputs=3")
cmd = ["ffmpeg","-v","error","-nostdin","-n"]
for path in inputs:
    cmd.extend(["-i",str(path)])
cmd.extend(["-filter_complex",";".join(filters),"-an","-r",str(fps),"-c:v","libx264","-crf","17",
            "-pix_fmt","yuv420p","-movflags","+faststart",str(args.out)])
subprocess.run(cmd,check=True)
