"""Render a contiguous guide range from an existing scene, using one depth scale throughout."""
import argparse
from pathlib import Path
import sys
import bpy

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("out", type=Path)
parser.add_argument("--range", nargs=2, type=int, required=True, metavar=("FIRST","LAST"))
parser.add_argument("--size", nargs=2, type=int, required=True, metavar=("WIDTH","HEIGHT"))
parser.add_argument("--number-from-zero", action="store_true", help="Number a standalone probe from zero.")
parser.add_argument("--depth", nargs=2, type=float, required=True, metavar=("NEAR","FAR"))
args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
sc = bpy.context.scene
first, last = args.range
near, far = args.depth
if not (sc.frame_start <= first <= last <= sc.frame_end and 0 <= near < far and min(args.size)>0 and sc.camera):
    parser.error("Check the active camera, timeline range, dimensions and depth limits.")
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
for i in range(first,last+1):
    sc.frame_set(i)
    index = i-first if args.number_from_zero else i
    sc.render.filepath = str((args.out / f"frame_{index:04d}.png").resolve())
    bpy.ops.render.render(write_still=True)
