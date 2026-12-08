"""Print the worker's measured result for a single Pi invocation."""
import json
from pathlib import Path
import sys


def receipt(run):
    reports = sorted(run.glob("scene-*/motion.json"), key=lambda path: path.stat().st_mtime_ns)
    if not reports:
        raise SystemExit(f"No completed measurement. See {run / 'planner.txt'}")
    report = reports[-1]
    result = json.loads(report.read_text())
    fields = ("subjects", "obstacles", "events", "by_obstacle", "dense", "thresholds")
    return {**{field: result[field] for field in fields},
            "frames_to_generate": len(result["source_frames"]) + result["tail_padding"],
            "report": str(report), "masks": str(report.with_name("masks.mkv")),
            "planner_summary": str(run / "planner.txt")}


if __name__ == "__main__":
    print(json.dumps(receipt(Path(sys.argv[1])), indent=2))
