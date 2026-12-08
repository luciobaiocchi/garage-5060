"""Feed ordered controls and a reference to local Wan, keeping the decoded frames losslessly."""
import argparse
import json
import os
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("recipe", type=Path)
parser.add_argument("depth", type=Path)
parser.add_argument("reference", type=Path)
parser.add_argument("out", type=Path)
parser.add_argument("--size", nargs=2, type=int, required=True, metavar=("WIDTH","HEIGHT"))
parser.add_argument("--vae-tile-size", nargs=2, type=int, metavar=("WIDTH", "HEIGHT"),
                    help="Process VAE encode and decode in spatial tiles of this many pixels.")
args = parser.parse_args()
if args.vae_tile_size and min(args.vae_tile_size) < 1:
    parser.error("Choose positive VAE tile dimensions.")
spec = json.loads(args.recipe.read_text())
controls = sorted(args.depth.glob("*.png"))
if not controls or (len(controls)-1) % 4 or [p.name for p in controls] != [f"frame_{i:04d}.png" for i in range(len(controls))]:
    parser.error("Expected 4k+1 consecutively numbered PNG controls, starting with frame_0000.png.")
args.out.mkdir(parents=True, exist_ok=False)
cmd = [os.environ["SD_CLI"], "-M", "vid_gen", "--diffusion-model", os.environ["VACE_GGUF"],
       "--t5xxl", os.environ["UMT5_GGUF"], "--vae", os.environ["WAN21_VAE"],
       "--control-video", str(args.depth.resolve()), "-i", str(args.reference.resolve(strict=True)),
       "--video-frames", str(len(controls)), "--fps", str(spec["fps"]), "-W", str(args.size[0]), "-H", str(args.size[1]),
       "--temporal-tiling", "--steps", str(spec["steps"]), "--cfg-scale", str(spec["cfg"]),
       "--sampling-method", spec["sampler"], "--flow-shift", str(spec["flow_shift"]), "-s", str(spec["seed"]),
       "-p", spec["prompt"], "-n", spec["negative"], "-o", str((args.out/"frame_%04d.png").resolve())]
if args.vae_tile_size:
    width, height = args.vae_tile_size
    cmd.extend(["--vae-tiling", "--vae-tile-size", f"{width}x{height}"])
subprocess.run(cmd, check=True)
if len(list(args.out.glob("frame_*.png"))) != len(controls):
    raise RuntimeError("The runtime returned an incomplete set of frames.")
subprocess.run(["ffmpeg","-nostdin","-v","error","-n","-framerate",str(spec["fps"]),"-i",str(args.out/"frame_%04d.png"),
                "-c:v","ffv1","-pix_fmt","bgr0",str(args.out/"decoded.mkv")],check=True)
