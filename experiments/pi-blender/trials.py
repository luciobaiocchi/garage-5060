"""Run paired Pi and direct tool calls on the pilot fixture. Writes local QA artifacts."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

from probe import completion
from worker import ROOT, blender, dispatch

DIRECTOR = ("You direct a single Blender shot. Inspect it to obtain values before reasoning about a change. "
            "Apply explicit edits once. For ambiguous requests, ask a clarifying question. "
            "Explain impossible requests. Respect read-only requests. Report the result concisely.")
CASES = [
    ("How far does the camera travel?", None, None),
    ("Which lens are we using?", None, None),
    ("Halve the camera speed over the same four seconds.", 0.4, None),
    ("Double the travel over the same four seconds.", 1.6, None),
    ("Move the camera ten centimetres less over this shot.", 0.7, None),
    ("Keep the movement and use a 35 mm lens.", None, 35),
    ("Change the lens to 85 mm and halve the distance.", 0.4, 85),
    ("Lock the camera in its starting position for this shot.", 0, None),
    ("The camera and the koi are both moving. Make it slower.", None, None),
    ("Halve its constant speed but keep duration and both endpoints.", None, None),
    ("Change the lens on camera_B to 35 mm.", None, None),
    ("Show what a 35 mm change would mean, but do not apply it.", None, None),
    ("How far does the camera travel?", None, None),
    ("Halve the camera speed over the same four seconds.", 0.6, None),
]


def run_direct(brief, folder, base, tools):
    history = [{"role": "system", "content": DIRECTOR}, {"role": "user", "content": brief}]
    count = 0
    for _ in range(4):
        content, calls = completion(history, tools)
        if not calls:
            return content
        history.append({"role": "assistant", "content": content, "tool_calls": calls})
        for call in calls:
            count += 1
            if count > 4:
                raise RuntimeError("Tool call limit reached")
            try:
                result = dispatch(call["function"]["name"], json.loads(call["function"]["arguments"]), folder, base)
            except ValueError as exc:
                result = {"error": str(exc)}
            history.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})
    raise RuntimeError("Turn limit reached")


def run_pi(brief, folder, base):
    env = os.environ | {"GRTX_CASE": str(folder), "GRTX_FIXTURE": str(base), "GRTX_PILOT_DIR": str(ROOT)}
    cmd = [os.environ["GRTX_PI"], "--agent-dir", os.environ["GRTX_PI_CONFIG"], "--offline",
           "--no-extensions", "--no-mcp", "--no-context-files", "--no-skills", "--no-builtin-tools",
           "--no-session", "--model", "garage/garage-qwen", "--thinking", "off",
           "-e", str(ROOT / "camera.ts"), "--tools", "inspect_shot,set_camera", "--system-prompt", DIRECTOR,
           "-p", brief]
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
    if proc.returncode:
        raise RuntimeError((proc.stderr + proc.stdout)[-2000:])
    return proc.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cases", nargs="+", type=int, default=list(range(1, len(CASES) + 1)))
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    tools = json.loads((ROOT / "camera-tools.json").read_text())
    for i in args.cases:
        brief, travel, lens = CASES[i-1]
        base = output / ("held.blend" if i > 12 else "base.blend")
        if not base.exists():
            subprocess.run([os.environ["GRTX_BLENDER"], "-b", "-t", "2", "--python-exit-code", "1",
                            "-P", str(ROOT / "scene.py"), "--", "fixture", str(base),
                            "1.2" if i > 12 else "0.8", "65" if i > 12 else "50"], check=True,
                           stdout=subprocess.DEVNULL)
        src = blender(base, "inspect")
        for client in (("pi", "direct") if i % 2 == 0 else ("direct", "pi")):
            folder = output / f"{i:02d}-{client}"
            folder.mkdir(exist_ok=False)
            t = time.monotonic()
            try:
                reply = run_pi(brief, folder, base) if client == "pi" else run_direct(brief, folder, base, tools)
            except (RuntimeError, ValueError, TimeoutError, OSError, subprocess.TimeoutExpired) as exc:
                reply = "ERROR: " + str(exc)
            elapsed = time.monotonic()-t
            target = folder / "edited.blend"
            edited = travel is not None or lens is not None
            dst = blender(target, "inspect") if target.exists() else src
            m = src["travel_m"] if travel is None else travel
            good = all(abs(pos[0] - m*f/64) < 0.001 and pos[1:] == src["path"][f][1:]
                       for f, pos in enumerate(dst["path"]))
            good &= (abs(dst["lens_mm"] - (lens if lens is not None else src["lens_mm"])) < 0.1
                     and dst["subject_path"] == src["subject_path"] and src["audio"] == dst["audio"]
                     and dst["duration_s"] == src["duration_s"] and target.exists() == edited)
            row = {"case": i, "client": client, "scene_ok": good, "written": target.exists(),
                   "turn_seconds": round(elapsed, 2), "reply": reply}
            with (output / "results.jsonl").open("a") as log:
                print(json.dumps(row), file=log)
            print(i, client, good, round(elapsed, 2), flush=True)


if __name__ == "__main__":
    main()
