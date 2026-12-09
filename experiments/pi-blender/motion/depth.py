"""Render a contiguous guide range from an existing scene, using one depth scale throughout."""
import argparse
import json
from pathlib import Path
import sys
import bpy

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("out", type=Path)
selection = parser.add_mutually_exclusive_group(required=True)
selection.add_argument("--range", nargs=2, type=int, metavar=("FIRST","LAST"))
selection.add_argument("--plan", type=Path, help="Render only the measured source positions.")
parser.add_argument("--size", nargs=2, type=int, required=True, metavar=("WIDTH","HEIGHT"))
parser.add_argument("--number-from-zero", action="store_true", help="Number a standalone probe from zero.")
parser.add_argument("--depth", nargs=2, type=float, required=True, metavar=("NEAR","FAR"))
args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
sc = bpy.context.scene
plan = json.loads(args.plan.read_text()) if args.plan else {}
frames = (plan["source_frames"] if args.plan
          else list(range(args.range[0], args.range[1]+1)))
near, far = args.depth
if not (frames and all(sc.frame_start <= f <= sc.frame_end for f in frames)
        and frames == sorted(set(frames)) and 0 <= near < far and min(args.size)>0 and sc.camera):
    parser.error("Check the active camera, timeline range, dimensions and depth limits.")
if args.number_from_zero:
    frames += [frames[-1]] * plan.get("tail_padding", 0)
args.out.mkdir(parents=True, exist_ok=False)
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 1
sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y = args.size
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.view_settings.view_transform = "Raw"
sc.world = bpy.data.worlds.new("Guide background")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0,0,0,1)
mat = bpy.data.materials.new("Guide depth")
mat.use_nodes = True
nodes, links = mat.node_tree.nodes, mat.node_tree.links
camera = nodes.new("ShaderNodeCameraData")
scale = nodes.new("ShaderNodeMapRange")
for key, value in (("From Min",near), ("From Max",far), ("To Min",1), ("To Max",0)):
    scale.inputs[key].default_value = value
emit = nodes.new("ShaderNodeEmission")
links.new(camera.outputs["View Z Depth"],scale.inputs["Value"])
links.new(scale.outputs["Result"],emit.inputs["Color"])
links.new(emit.outputs[0],nodes.get("Material Output").inputs["Surface"])
sc.view_layers[0].material_override = mat
for position, i in enumerate(frames):
    sc.frame_set(i)
    index = position if args.number_from_zero else i
    sc.render.filepath = str((args.out / f"frame_{index:04d}.png").resolve())
    bpy.ops.render.render(write_still=True)
