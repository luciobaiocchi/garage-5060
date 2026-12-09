"""Check duplicate deliveries and response loss using a disposable Blender scene revision."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sqlite3
import tempfile

from worker import dispatch


def apply(params):
    return dispatch("set_camera", {"camera": "camera_A", "travel_m": 0.4}, *params)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    base = parser.parse_args().fixture.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        with ProcessPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(apply, [(folder, base)] * 2))
        assert results[0] == results[1] and results[0]["travel_m"] == 0.4
        target = folder / "edited.blend"
        timestamp = target.stat().st_mtime_ns
        # The file was published, but SQLite has no completion receipt.
        with sqlite3.connect(folder / "intent.sqlite") as db:
            db.execute("update edit set finished=NULL where id=1")
        assert apply((folder, base)) == results[0]
        assert target.stat().st_mtime_ns == timestamp
        try:
            dispatch("set_camera", {"camera": "camera_A", "travel_m": 0.5}, folder, base)
        except ValueError:
            pass
        else:
            raise RuntimeError("Conflicting retry was accepted")
        assert list(folder.glob("*.blend")) == [target]
        print("PASS: concurrent duplicate, missing completion receipt, conflicting replay")


if __name__ == "__main__":
    main()
