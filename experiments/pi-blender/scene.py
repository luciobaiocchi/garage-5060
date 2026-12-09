"""Blender 4.5 background worker for the camera pilot. All edits create a new file."""
import hashlib
import json
import sys
import wave
from pathlib import Path

import bpy
from mathutils import Vector

op, *args = sys.argv[sys.argv.index("--") + 1:]
scene = bpy.context.scene


def linear(obj):
    for curve in obj.animation_data.action.fcurves:
        for point in curve.keyframe_points:
            point.interpolation = "LINEAR"


def travel(camera, meters):
    for frame, x in [(0, 0), (64, meters)]:
        camera.location.x = x
        camera.keyframe_insert(data_path="location", index=0, frame=frame)
    linear(camera)


def summary():
    camera = scene.camera
    points = []
    subjects = []
    for frame in range(65):
        scene.frame_set(frame)
        points.append(list(camera.matrix_world.translation))
        subjects.append(list(scene.objects["koi"].matrix_world.translation))
    scene.frame_set(0)
    strip = scene.sequence_editor.strips["water"]
    audio = Path(bpy.path.abspath(strip.sound.filepath))
    return dict(camera=camera.name, travel_m=round(points[-1][0] - points[0][0], 5),
                lens_mm=camera.data.lens, duration_s=(scene.frame_end - scene.frame_start) / scene.render.fps, path=points, subject_path=subjects,
                audio=[hashlib.sha256(audio.read_bytes()).hexdigest(), strip.frame_final_start, strip.frame_final_end])


if op == "fixture":
    target, meters, lens = args
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 16
    scene.frame_start, scene.frame_end = 0, 64
    bpy.ops.object.camera_add(location=(0, -4, 3))
    cam = bpy.context.object
    cam.name = "camera_A"
    cam.rotation_euler = (Vector((0, 0, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    cam.data.lens = float(lens)
    travel(cam, float(meters))
    bpy.ops.mesh.primitive_uv_sphere_add()
    fish = bpy.context.object
    fish.name = "koi"
    fish.scale = (0.55, 0.18, 0.15)
    for frame, y in [(0, -0.2), (64, 0.6)]:
        fish.location.y = y
        fish.keyframe_insert(data_path="location", index=1, frame=frame)
    linear(fish)
    bpy.ops.mesh.primitive_plane_add(size=10, location=(0, 0, -0.25))
    bpy.ops.object.light_add(type="AREA", location=(0, 0, 3))
    bpy.context.object.data.energy = 250
    bpy.context.object.data.size = 4
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 1
    scene.render.resolution_x, scene.render.resolution_y = 256, 144
    scene.render.resolution_percentage = 100
    wav = Path(target).resolve().parent / "pilot-audio.wav"
    if not wav.exists():
        with wave.open(str(wav), "wb") as stream:
            stream.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            stream.writeframes(b"\0\0" * 32000)
    scene.sequence_editor_create().strips.new_sound("water", str(wav), 1, 0)
    scene.render.use_sequencer = False
    scene.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(target).resolve()))
elif op == "edit":
    target, raw = args
    patch = json.loads(raw)
    if "travel_m" in patch:
        travel(scene.camera, patch["travel_m"])
    if "lens_mm" in patch:
        scene.camera.data.lens = patch["lens_mm"]
    scene.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(target).resolve()))
elif op == "blockout":
    target, raw = args
    layout = json.loads(raw)
    if set(layout) != {"start_x", "end_x", "rock_x"} or not all(
        type(v) in (float, int) and -1 <= v <= 1 for v in layout.values()
    ):
        raise ValueError("Invalid blockout positions")
    fish = scene.objects["koi"]
    fish.animation_data_clear()
    for frame, x in [(0, layout["start_x"]), (32, layout["end_x"])]:
        fish.location = (x, 0.15, 0.0)
        fish.keyframe_insert(data_path="location", frame=frame)
    linear(fish)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.28,
                                          location=(layout["rock_x"], -0.5, 0.0))
    bpy.context.object.name = "foreground_rock"
    scene.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(target).resolve()))
elif op == "preview":
    scene.frame_set(32)
    scene.render.filepath = args[0]
    bpy.ops.render.render(write_still=True)
elif op == "inspect":
    print("GRTX_SCENE " + json.dumps(summary()))
else:
    raise ValueError(f"Unknown operation {op}")
