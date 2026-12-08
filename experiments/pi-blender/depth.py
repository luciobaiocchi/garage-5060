"""Render 33 control images from the edited pilot scene using CPU Cycles."""
import sys
from pathlib import Path

import bpy

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
# Static foreground landmarks make parallax and occlusion visible in a grey blockout.
for x, y, radius in [(-0.7, 0.1, 0.20), (0.50, -0.50, 0.27), (0.85, 0.6, 0.18)]:
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius, location=(x, y, -0.12))
    bpy.context.object.name = "gravel"

depth = bpy.data.materials.new("Camera-space depth")
depth.use_nodes = True
nodes = depth.node_tree.nodes
links = depth.node_tree.links
camera = nodes.new("ShaderNodeCameraData")
mapping = nodes.new("ShaderNodeMapRange")
for key, value in [("From Min", 3.5), ("From Max", 7.0), ("To Min", 1.0), ("To Max", 0.0)]:
    mapping.inputs[key].default_value = value
links.new(camera.outputs["View Z Depth"], mapping.inputs["Value"])
emission = nodes.new("ShaderNodeEmission")
links.new(mapping.outputs["Result"], emission.inputs["Color"])
links.new(emission.outputs[0], nodes.get("Material Output").inputs["Surface"])
scene.view_layers[0].material_override = depth
scene.view_settings.view_transform = "Raw"
scene.render.resolution_x, scene.render.resolution_y = 512, 288
scene.cycles.use_denoising = False
for i in range(33):
    scene.frame_set(i * 2)
    scene.render.filepath = str(out / f"frame_{i:04d}.png")
    bpy.ops.render.render(write_still=True)
