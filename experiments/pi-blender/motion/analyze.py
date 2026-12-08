"""Blender background worker for camera-space visibility and geometric events."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils.bvhtree import BVHTree
import numpy as np


def mesh_depth(scene, objects, deps, shape):
    """Rasterize evaluated triangles into camera-space depth at pixel centres."""
    height, width = shape
    depth = np.full(shape, np.inf, dtype=np.float32)
    trees = []
    for obj in objects:
        evaluated = obj.evaluated_get(deps)
        mesh = evaluated.to_mesh()
        try:
            mesh.calc_loop_triangles()
            world = [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
            faces = [tuple(face.vertices) for face in mesh.loop_triangles]
            trees.append(BVHTree.FromPolygons(world, faces, all_triangles=True))
            uv = np.array([tuple(world_to_camera_view(scene, scene.camera, v)) for v in world])
            uv[:, 0] *= width
            uv[:, 1] = (1 - uv[:, 1]) * height
            for tri in faces:
                a, b, c = uv[list(tri)]
                if max(a[2], b[2], c[2]) < scene.camera.data.clip_start:
                    continue
                if min(a[2], b[2], c[2]) < scene.camera.data.clip_start:
                    raise ValueError(f"{obj.name} crosses the near plane; reframe the audit camera.")
                xmin = max(0, math.floor(min(a[0], b[0], c[0])))
                xmax = min(width, math.ceil(max(a[0], b[0], c[0])))
                ymin = max(0, math.floor(min(a[1], b[1], c[1])))
                ymax = min(height, math.ceil(max(a[1], b[1], c[1])))
                if xmin >= xmax or ymin >= ymax:
                    continue
                det = (b[1]-c[1])*(a[0]-c[0]) + (c[0]-b[0])*(a[1]-c[1])
                if abs(det) < 1e-8:
                    continue
                y, x = np.ogrid[ymin:ymax, xmin:xmax]
                x = x + .5 - c[0]
                y = y + .5 - c[1]
                u = ((b[1]-c[1])*x + (c[0]-b[0])*y) / det
                v = ((c[1]-a[1])*x + (a[0]-c[0])*y) / det
                w = 1-u-v
                inside = (u >= 0) & (v >= 0) & (w >= 0)
                region = depth[ymin:ymax, xmin:xmax]
                if scene.camera.data.type == "ORTHO":
                    z = u*a[2] + v*b[2] + w*c[2]
                else:
                    with np.errstate(divide="ignore", invalid="ignore"):
                        z = 1/(u/a[2] + v/b[2] + w/c[2])
                inside &= z <= scene.camera.data.clip_end
                region[inside] = np.minimum(region[inside], z[inside])
        finally:
            evaluated.to_mesh_clear()
    return depth, trees


def groups(frames):
    intervals = []
    for frame in sorted(frames):
        if intervals and frame == intervals[-1][1] + 1:
            intervals[-1][1] = frame
        else:
            intervals.append([frame, frame])
    return intervals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List mesh objects and camera without changing the scene.")
    parser.add_argument("--subject", default=[], action="append")
    parser.add_argument("--obstacle", default=[], action="append")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--hidden", type=float, default=.02)
    parser.add_argument("--turn-degrees", type=float, default=25)
    parser.add_argument("--padding", type=int, default=4)
    parser.add_argument("--stride", type=int, default=5)
    parser.add_argument("--frame-multiple", type=int, default=1, help="Require k*m+1 model inputs, e.g. 4 for Wan.")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not (0 < args.hidden <= 1 and 0 < args.turn_degrees <= 180 and args.padding >= 0 and args.stride >= 1 and args.frame_multiple >= 1):
        parser.error("Invalid event thresholds or stride.")
    scene = bpy.context.scene
    if args.list:
        listing = {"camera": scene.camera.name if scene.camera else None, "range": [scene.frame_start,scene.frame_end],
                   "meshes": sorted(obj.name for obj in scene.objects if obj.type == "MESH" and not obj.hide_render)}
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out/"scene.json").write_text(json.dumps(listing, indent=2))
        return
    if not args.subject:
        parser.error("Choose at least one subject mesh.")
    if scene.render.use_border:
        parser.error("The mask rasterizer requires the full camera frame.")
    if not scene.camera or scene.camera.data.type not in ("ORTHO", "PERSP"):
        parser.error("Select an orthographic or perspective scene camera.")
    subjects = [scene.objects[name] for name in args.subject]
    obstacles = [scene.objects[name] for name in args.obstacle]
    if set(subjects) & set(obstacles) or any(o.type != "MESH" for o in subjects + obstacles):
        parser.error("Choose disjoint mesh subjects and obstacles.")
    scale = scene.render.resolution_percentage / 100
    width, height = (int(value * scale) for value in (scene.render.resolution_x, scene.render.resolution_y))
    folder = args.out
    folder.mkdir(parents=True, exist_ok=True)
    first, last = scene.frame_start, scene.frame_end
    frames = list(range(first, last+1))
    fps = scene.render.fps / scene.render.fps_base
    events = {"occlusion": [], "mesh_intersection": [], "turn": [], "frame_entry_exit": []}
    by_obstacle = {obj.name: {"occlusion": [], "mesh_intersection": []} for obj in obstacles}
    trajectory, samples = [], []
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-video_size", f"{width}x{height}", "-framerate", str(fps), "-i", "pipe:0",
           "-c:v", "ffv1", "-pix_fmt", "bgr0", str(folder / "masks.mkv")]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        for frame in frames:
            scene.frame_set(frame)
            deps = bpy.context.evaluated_depsgraph_get()
            hull, hull_trees = mesh_depth(scene, subjects, deps, (height, width))
            silhouette = np.isfinite(hull)
            coverage = int(silhouette.sum())
            post = np.full_like(hull, np.inf)
            intersection = False
            for obj in obstacles:
                layer, trees = mesh_depth(scene, [obj], deps, (height, width))
                np.minimum(post, layer, out=post)
                if coverage and np.count_nonzero(silhouette & (layer < hull)) / coverage >= args.hidden:
                    by_obstacle[obj.name]["occlusion"].append(frame)
                if any(a.overlap(b) for a in hull_trees for b in trees):
                    by_obstacle[obj.name]["mesh_intersection"].append(frame)
                    intersection = True
            hidden = silhouette & (post < hull)
            fraction = float(hidden.sum()/coverage) if coverage else None
            if samples and bool(coverage) != bool(samples[-1]["projected_pixels"]):
                events["frame_entry_exit"].append(frame)
            if fraction is not None and fraction >= args.hidden:
                events["occlusion"].append(frame)
            if intersection:
                events["mesh_intersection"].append(frame)
            trajectory.append(np.mean([tuple(o.evaluated_get(deps).matrix_world.translation) for o in subjects], axis=0))
            y, x = np.where(silhouette)
            bounds = [int(x.min()), int(y.min()), int(x.max()+1), int(y.max()+1)] if coverage else None
            samples.append({"frame": frame, "projected_pixels": coverage, "subject_box": bounds, "visible_pixels": int((silhouette & ~hidden).sum()),
                            "hidden_fraction": fraction})
            rgb = np.stack((silhouette & ~hidden, np.isfinite(post) & (post < hull), hidden), axis=-1)
            encoder.stdin.write((rgb.astype(np.uint8)*255).tobytes())
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("Mask encoder failed.")
    radius = max(1, round(fps / 4))
    for i in range(radius, len(frames)-radius):
        before, after = trajectory[i]-trajectory[i-radius], trajectory[i+radius]-trajectory[i]
        length = np.linalg.norm(before) * np.linalg.norm(after)
        if length > 1e-10 and math.degrees(math.acos(np.clip(before @ after / length, -1, 1))) >= args.turn_degrees:
            events["turn"].append(frames[i])
    dense = set()
    for points in events.values():
        for frame in points:
            dense.update(range(max(first, frame-args.padding), min(last, frame+args.padding)+1))
    selected = dense | set(frames[::args.stride]) | {last}
    # Wan accepts 4k+1 inputs. Split the largest remaining gaps until aligned.
    while (len(selected)-1) % args.frame_multiple:
        ordered = sorted(selected)
        a, b = max(zip(ordered, ordered[1:]), key=lambda pair: pair[1]-pair[0], default=(first, first))
        if b-a < 2:
            break
        selected.add((a+b)//2)
    tail_padding = (1-len(selected)) % args.frame_multiple
    report = {"fps": fps, "size": [width,height], "subjects": args.subject, "obstacles": args.obstacle,
              "thresholds": {"hidden":args.hidden,"turn_degrees":args.turn_degrees,"padding":args.padding,"stride":args.stride,"frame_multiple":args.frame_multiple},
              "by_obstacle": {name:{event:groups(points) for event,points in findings.items()}
                              for name,findings in by_obstacle.items()},
              "events": {name:groups(points) for name,points in events.items()}, "dense":groups(dense),
              "source_frames":sorted(selected), "tail_padding":tail_padding, "samples":samples}
    (folder/"motion.json").write_text(json.dumps(report,indent=2))
    print("MOTION", report["events"], report["dense"], len(selected), flush=True)


if __name__ == "__main__":
    main()
