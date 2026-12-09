"""One private pilot workspace per user instruction. Blender owns the scene state."""
import fcntl
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def blender(scene, op, *args):
    cmd = [os.environ["GRTX_BLENDER"], "-b", str(scene), "-t", "2",
           "--python-exit-code", "1", "-P", str(ROOT / "scene.py"), "--", op, *args]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if p.returncode:
        raise RuntimeError((p.stderr + p.stdout)[-1500:])
    if op == "inspect":
        return json.loads(next(line.removeprefix("GRTX_SCENE ") for line in p.stdout.splitlines()
                               if line.startswith("GRTX_SCENE ")))


def dispatch(name, args, folder, base):
    if not isinstance(args, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "edited.blend"
    with (folder / "worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if name == "inspect_shot" and not args:
            info = blender(target if target.exists() else base, "inspect")
            return {k: info[k] for k in ("camera", "lens_mm", "travel_m", "duration_s")} | {"subject": "koi"}
        if name != "set_camera" or args.get("camera") != "camera_A":
            raise ValueError("Available camera: camera_A. Inspect the shot if needed.")
        patch = {k: v for k, v in args.items() if k != "camera"}
        limits = {"travel_m": (0, 3), "lens_mm": (12, 150)}
        if not patch or patch.keys() - limits.keys():
            raise ValueError("Specify travel_m or lens_mm or both.")
        for k, v in patch.items():
            low, high = limits[k]
            if type(v) not in (int, float) or not math.isfinite(v) or not low <= v <= high:
                raise ValueError(f"{k} must be a number from {low} to {high}.")
        data = json.dumps(patch, sort_keys=True)
        with sqlite3.connect(folder / "intent.sqlite") as db:
            db.execute("create table if not exists edit (id integer primary key, base text, patch text, finished real)")
            row = db.execute("select base,patch from edit where id=1").fetchone()
            rev = str(base.resolve()) + ":" + str(base.stat().st_mtime_ns)
            if row and row != (rev, data):
                raise ValueError("This instruction already has a different edit or base revision.")
            db.execute("insert or ignore into edit values(1,?,?,NULL)", (rev, data))
            db.commit()
            if not target.exists():
                staging = folder / "pending.blend"
                blender(base, "edit", str(staging), data)
                os.replace(staging, target)
            measured = blender(target, "inspect")
            for key, expected in patch.items():
                if abs(measured[key] - expected) > 0.0001:
                    raise RuntimeError(f"Saved scene failed verification for {key}")
            db.execute("update edit set finished=coalesce(finished,?) where id=1", (time.time(),))
        return {"revision": "edited", "camera": measured["camera"],
                "travel_m": measured["travel_m"], "lens_mm": measured["lens_mm"],
                "duration_s": measured["duration_s"]}



if __name__ == "__main__":
    try:
        result = dispatch(sys.argv[1], json.loads(sys.argv[2]), Path(os.environ["GRTX_CASE"]),
                          Path(os.environ["GRTX_FIXTURE"]))
    except (ValueError, RuntimeError) as error:
        result = {"error": str(error)}
    print(json.dumps(result))
