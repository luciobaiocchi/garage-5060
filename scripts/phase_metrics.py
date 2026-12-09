"""Bounded, phase-aware telemetry for a single-user Linux inference benchmark."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import select
import socket
import sys
import subprocess
import tempfile
import threading
import time
import uuid

from phase_collector import Collector, PHASES
from phase_report import (
    add_stats, digest, export_requests, latency_observation, lookup, lookup_ref,
    receipt_path, requests, stat,
)
# These reporting helpers were originally exposed by this module.
from phase_collector import MAX_BUCKETS as MAX_BUCKETS, MAX_LABELS as MAX_LABELS
from phase_probe import Probe as Probe
from phase_report import (
    LATENCY_BOUNDS as LATENCY_BOUNDS, add_requests as add_requests,
    bounded_intervals as bounded_intervals, clean_stats as clean_stats,
    export_phases as export_phases, merge_histograms as merge_histograms,
    normalize_label as normalize_label, phases_add as phases_add,
    quantile_bound as quantile_bound, ram_dir as ram_dir, reopen_stats as reopen_stats,
)


SOCKET_ENV = "GARAGE_PHASE_SOCKET"
_active = None
_clients = {}


class Meter:
    def __init__(self, case_id=None, instance=None, path=None):
        self.case_id = case_id
        self.instance_id = instance
        self.path = path
        self.sha = None
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) if path else None
        if self.sock:
            self.sock.settimeout(0.1)
        self.dropped = 0
        self.last_delivery = None
        self.previous_one = False
        self.delivery_stats = {}
        self.delivery_bins = {}

    def emit(self, op, at=None, **fields):
        if self.sock is None:
            return
        raw = json.dumps(
            dict(op=op, at=time.monotonic() if at is None else at, **fields), separators=(",", ":")
        ).encode()
        try:
            self.sock.sendto(raw, self.path)
        except OSError:
            self.dropped += 1

    def phase(self, name, *, at=None):
        if name not in PHASES:
            raise ValueError("Unknown measurement phase " + str(name))
        self.emit("phase", at, phase=name)

    def bind_pid(self, pid):
        if pid is not None:
            self.emit("pid", pid=int(pid))

    set_pid = bind_pid

    def request_start(self, label=None, *, streaming=False, at=None):
        self.last_delivery = None
        self.previous_one = False
        self.delivery_stats = {}
        self.delivery_bins = {}
        self.emit("start", at, label=label, streaming=streaming)

    def first_token(self, at=None):
        if self.last_delivery is None:
            self.last_delivery = time.monotonic() if at is None else at
            self.emit("first", self.last_delivery)

    def stream_event(self, token_count=None, *, at=None):
        # Runs in the request client. Only the first boundary and the final
        # histogram cross the socket, irrespective of how many tokens arrive.
        if self.sock is None:
            return
        now = time.monotonic() if at is None else at
        if self.last_delivery is None:
            self.first_token(now)
        else:
            gap = (now - self.last_delivery) * 1000
            if gap >= 0:
                keys = ["stream_chunk_gap"]
                if token_count == 1 and self.previous_one:
                    keys.append("single_token_delivery_gap")
                for k in keys:
                    add_stats(self.delivery_stats, {k: stat(gap)})
                    latency_observation(self.delivery_bins, k, gap)
        self.last_delivery = now
        self.previous_one = token_count == 1

    def request_end(self, timings=None, *, output_n=None, cache_n=None, at=None, native_serial=False):
        self.emit(
            "end",
            at,
            timings=timings or {},
            output_n=output_n,
            cache_n=cache_n,
            native_serial=native_serial,
            delivery=dict(latency=self.delivery_stats, histograms=self.delivery_bins),
        )

    def record_native(self, timings, *, output_n=None, cache_n=None):
        self.emit("native", timings=timings or {}, output_n=output_n, cache_n=cache_n)

    def child_env(self, env=None):
        result = dict(os.environ if env is None else env)
        if self.path:
            result.update(
                GARAGE_PHASE_SOCKET=self.path,
                GARAGE_PHASE_CASE=self.case_id,
                GARAGE_PHASE_INSTANCE=self.instance_id,
            )
        return result

    def receipt_ref(self):
        if self.instance_id is None:
            return None
        ref = dict(case_id=self.case_id, instance_id=self.instance_id)
        if self.sha:
            ref["sha256"] = self.sha
        return ref

    ref = receipt_ref


def listener_pid(port):
    """Return a single visible Linux TCP listener for a local benchmark, if known."""
    if sys.platform != "linux":
        return None
    try:
        result = subprocess.run(["ss", "-Hltnp", f"sport = :{int(port)}"],
                                capture_output=True, text=True, timeout=3, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    matches = set(re.findall(r"pid=(\d+)", result.stdout))
    return int(matches.pop()) if len(matches) == 1 else None


def current():
    path = os.environ.get(SOCKET_ENV)
    if _active and _active[0] == os.getpid():
        return _active[1]
    if not path:
        return Meter()
    key = (os.getpid(), path)
    if key not in _clients:
        _clients[key] = Meter(os.environ["GARAGE_PHASE_CASE"], os.environ["GARAGE_PHASE_INSTANCE"], path)
    return _clients[key]


@contextmanager
def observe(case_id, engine=None, pid=None, *, identity=None, ram=None):
    global _active
    if sys.platform != "linux":
        yield Meter()
        return
    parent = current()
    if parent.path:
        if pid:
            parent.bind_pid(pid)
        yield parent
        return
    case_id = str(case_id)
    if not case_id or len(case_id) > 512:
        raise ValueError("Invalid telemetry case id")
    instance = uuid.uuid4().hex
    started = time.monotonic()
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    with tempfile.TemporaryDirectory(
        prefix="gpm-", dir=runtime if runtime and Path(runtime).is_dir() else None
    ) as td:
        path = str(Path(td) / "events")
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as receiver:
            receiver.bind(path)
            meter = Meter(case_id, instance, path)
            old = {k: os.environ.get(k) for k in (SOCKET_ENV, "GARAGE_PHASE_CASE", "GARAGE_PHASE_INSTANCE")}
            os.environ.update({k: v for k, v in meter.child_env({}).items() if k in old})
            _active = os.getpid(), meter
            result = {}

            def collect():
                try:
                    c = Collector(started, pid)
                    due = time.monotonic()
                    while True:
                        readable, _, _ = select.select([receiver], [], [], max(0, due - time.monotonic()))
                        if readable:
                            e = json.loads(receiver.recv(65536))
                            if e["op"] == "close":
                                result.update(c.finish(e["at"]))
                                return
                            c.event(e)
                            if e["op"] in ("first", "start", "phase", "pid"):
                                due = min(due, time.monotonic() + 0.015)
                        if time.monotonic() >= due:
                            c.sample()
                            due = time.monotonic() + c.interval(time.monotonic())
                except Exception as exc:
                    result.update(
                        method="adaptive_nvml_procfs",
                        telemetry_error=type(exc).__name__ + ": " + str(exc)[:180],
                        phases={},
                        requests=export_requests(requests()),
                        by_request_label={},
                    )

            th = threading.Thread(target=collect, daemon=True)
            th.start()
            status = "interrupted"
            try:
                yield meter
                status = "complete"
            finally:
                end = time.monotonic()
                meter.emit("close", end)
                th.join(3)
                for k, v in old.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
                _active = None
                meter.sock.close()
                if th.is_alive():
                    result["telemetry_error"] = "collector did not stop in time"
                record = dict(
                    schema_version=1,
                    case_id=case_id,
                    instance_id=instance,
                    engine=engine,
                    identity=identity or {},
                    boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                    status=(
                        "telemetry_error"
                        if result.get("telemetry_error")
                        else "partial"
                        if status == "complete" and (meter.dropped or result.get("diagnostics"))
                        else status
                    ),
                    elapsed_ms=round(1000 * (end - started), 3),
                    dropped_local_events=meter.dropped,
                    **result,
                )
                dest = receipt_path(case_id, instance, ram)
                dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                payload = json.dumps(record, separators=(",", ":"), allow_nan=False).encode()
                temp = dest.with_suffix(".tmp")
                with temp.open("xb") as f:
                    f.write(payload)
                try:
                    os.link(temp, dest)
                finally:
                    temp.unlink(missing_ok=True)
                meter.sha = digest(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("run", "attach"):
        p = sub.add_parser(action)
        p.add_argument("--case", required=True)
        p.add_argument("--engine")
        p.add_argument("--ram")
        if action == "run":
            p.add_argument("--server-pid", type=int, help="already-running server to measure")
            p.add_argument("command", nargs=argparse.REMAINDER)
        else:
            p.add_argument("--pid", type=int, required=True)
    p = sub.add_parser("phase")
    p.add_argument("name", choices=sorted(PHASES))
    p = sub.add_parser("pid")
    p.add_argument("pid", type=int)
    p = sub.add_parser("start")
    p.add_argument("--label")
    p.add_argument("--streaming", action="store_true")
    sub.add_parser("first")
    p = sub.add_parser("end")
    p.add_argument("--timings", type=json.loads)
    p.add_argument("--output-n", type=int)
    p.add_argument("--native-serial", action="store_true")
    p = sub.add_parser("show")
    p.add_argument("--case", required=True)
    p.add_argument("--instance")
    p.add_argument("--ram")
    p.add_argument("--label", action="append")
    a = parser.parse_args()
    if a.action == "show":
        found = lookup(a.case, a.ram, a.instance)
        if not found:
            parser.error("No telemetry for the requested case")
        view = lookup_ref({"case_id":a.case,"instance_id":found["instance_id"]}, a.ram, a.label)
        if not view:
            parser.error("No telemetry for the requested labels")
        print(json.dumps(view,indent=2))
        return 0
    if a.action in ("run", "attach"):
        with observe(a.case, a.engine, ram=a.ram) as m:
            if a.action == "attach":
                with os.fdopen(os.pidfd_open(a.pid), "rb") as handle:
                    m.bind_pid(a.pid)
                    m.phase("request")
                    select.select([handle], [], [])
                return 0
            cmd = a.command[1:] if a.command[:1] == ["--"] else a.command
            if not cmd:
                parser.error("run needs a command after --")
            child = subprocess.Popen(cmd, env=m.child_env())
            m.bind_pid(a.server_pid or child.pid)
            try:
                return child.wait()
            finally:
                if child.poll() is None:
                    child.terminate()
                    child.wait()
    m = current()
    if a.action == "phase":
        m.phase(a.name)
    elif a.action == "pid":
        m.bind_pid(a.pid)
    elif a.action == "start":
        m.request_start(a.label, streaming=a.streaming)
    elif a.action == "first":
        m.first_token()
    elif a.action == "end":
        m.request_end(a.timings, output_n=a.output_n, native_serial=a.native_serial)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
