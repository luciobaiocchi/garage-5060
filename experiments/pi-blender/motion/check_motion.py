"""Build an independent orthographic dolly fixture for the visibility and contact tools."""
import bpy
import sys
from pathlib import Path
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 320, 192, 100
sc.frame_start, sc.frame_end, sc.render.fps = 0, 64, 16
bpy.ops.object.camera_add(location=(0,-8,0))
cam = bpy.context.object
cam.rotation_euler = Vector((0,1,0)).to_track_quat("-Z","Y").to_euler()
cam.data.type, cam.data.ortho_scale, sc.camera = "ORTHO", 6, cam

def cube(name, location, scale):
    bpy.ops.mesh.primitive_cube_add(size=1,location=location)
    obj = bpy.context.object
    obj.name, obj.scale = name, scale
    return obj

mover = cube("Cart", (-2,1,0), (.44,.38,.48))
cube("Column", (0,0,0), (.8,.4,1.3))
cube("Stop", (1.7,-.6,0), (.5,.45,.6))
for f in range(65):
    mover.location = (-2+3.7*min(f,40)/40, 1-max(f-40,0)*2.1/24, 0)
    mover.keyframe_insert(data_path="location",frame=f)
bpy.ops.wm.save_as_mainfile(filepath=str(Path(sys.argv[-1]).resolve()))
