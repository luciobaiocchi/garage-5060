"""Bounded, phase-aware telemetry for a single-user Linux inference benchmark."""

import argparse
import bisect
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import select
import socket
import statistics
import sys
import subprocess
import tempfile
import threading
import time
import uuid

from phase_probe import Probe


PHASES = {
    "load",
    "warmup",
    "tokenize",
    "idle",
    "between",
    "teardown",
    "prefill",
    "decode",
    "request",
    "kernel",
}
MAX_LABELS = 16
MAX_BUCKETS = 256
# Fixed millisecond buckets record a distribution in constant space. Percentiles
# are bucket upper bounds. The final bucket has no finite upper bound.
LATENCY_BOUNDS = (
    0.25,
    0.5,
    1,
    2,
    3,
    4,
    5,
    6,
    8,
    10,
    12,
    16,
    20,
    25,
    32,
    50,
    75,
    100,
    150,
    250,
    500,
    1000,
    2000,
    5000,
    10000,
    20000,
    30000,
    60000,
    120000,
    300000,
    600000,
    1200000,
    3600000,
)
SOCKET_ENV = "GARAGE_PHASE_SOCKET"
_active = None
_clients = {}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def ram_dir(ram=None):
    if ram is not None or os.environ.get("GARAGE_RAM"):
        return Path(ram or os.environ["GARAGE_RAM"])
    return Path(os.environ.get("XDG_RUNTIME_DIR", "/dev/shm")) / f"garage-telemetry-{os.getuid()}"


def receipt_path(case, instance, ram):
    if not re.fullmatch("[a-f0-9]{32}", instance):
        raise ValueError("Invalid telemetry instance")
    return ram_dir(ram) / "phase-metrics" / digest(case.encode())[:24] / (instance + ".json")


def lookup(case_id, ram=None, instance_id=None):
    if instance_id:
        path = receipt_path(case_id, instance_id, ram)
    else:
        folder = receipt_path(case_id, "0" * 32, ram).parent
        paths = sorted(folder.glob("*.json"), key=lambda p: p.stat().st_mtime_ns)
        if not paths:
            return None
        path = paths[-1]
    if not path.is_file():
        return None
    d = json.loads(path.read_bytes())
    if d.get("case_id") != case_id or d.get("instance_id") != path.stem or d.get("schema_version") != 1:
        raise ValueError("Telemetry case identity mismatch")
    return d


def stat(value, weight=1):
    return [value * weight, weight, value, value, 1]


def add_stats(dest, src):
    for k, b in src.items():
        a = dest.get(k)
        if a is None:
            dest[k] = list(b)
        else:
            a[0] += b[0]
            a[1] += b[1]
            a[2] = min(a[2], b[2])
            a[3] = max(a[3], b[3])
            a[4] += b[4]


def clean_stats(values):
    return {
        k: dict(
            mean=round(v[0] / v[1], 4),
            min=round(v[2], 4),
            max=round(v[3], 4),
            samples=v[4],
            weight=round(v[1], 6),
        )
        for k, v in values.items()
        if v[1] > 0
    }


def reopen_stats(values):
    return {
        k: [v["mean"] * v["weight"], v["weight"], v["min"], v["max"], v["samples"]] for k, v in values.items()
    }


def phases_add(phases, key, elapsed=0, samples=0, metrics=None):
    p = phases.setdefault(key, dict(elapsed_ms=0.0, samples=0, metrics={}))
    p["elapsed_ms"] += elapsed * 1000
    p["samples"] += samples
    if metrics:
        add_stats(p["metrics"], metrics)


def export_phases(phases):
    return {
        k: dict(
            elapsed_ms=round(p["elapsed_ms"], 3),
            samples=p["samples"],
            sampled_ms=round(1000 * max((v[1] for v in p["metrics"].values()), default=0), 3),
            metrics=clean_stats(p["metrics"]),
        )
        for k, p in phases.items()
    }


def latency_observation(histograms, key, value):
    bins = histograms.setdefault(key, [0] * (len(LATENCY_BOUNDS) + 1))
    bins[bisect.bisect_left(LATENCY_BOUNDS, value)] += 1


def merge_histograms(dest, src):
    for k, bins in src.items():
        if len(bins) != len(LATENCY_BOUNDS) + 1 or any(type(n) is not int or n < 0 for n in bins):
            raise ValueError("Invalid latency histogram")
        target = dest.setdefault(k, [0] * len(bins))
        for i, n in enumerate(bins):
            target[i] += n


def quantile_bound(bins, q):
    stop = math.ceil(q * sum(bins))
    count = 0
    for i, n in enumerate(bins):
        count += n
        if count >= stop:
            return LATENCY_BOUNDS[i] if i < len(LATENCY_BOUNDS) else None


def requests():
    return dict(
        count=0,
        first_token_observed=0,
        native_serial_count=0,
        latency_ms={},
        finish_methods={},
        histograms={},
    )


def add_requests(dest, src):
    for n in ("count", "first_token_observed", "native_serial_count"):
        dest[n] += src[n]
    add_stats(dest["latency_ms"], src["latency_ms"])
    merge_histograms(dest["histograms"], src.get("histograms", {}))
    for k, v in src["finish_methods"].items():
        dest["finish_methods"][k] = dest["finish_methods"].get(k, 0) + v


def export_requests(r):
    latency = clean_stats(r["latency_ms"])
    for k, b in r["histograms"].items():
        if k not in latency:
            continue
        if sum(b) >= 3:
            latency[k]["p50_upper_ms"] = quantile_bound(b, 0.5)
        if sum(b) >= 20:
            latency[k]["p95_upper_ms"] = quantile_bound(b, 0.95)
    return dict(r, latency_ms=latency)


def normalize_label(value):
    v = str(value) if value is not None else "unlabelled"
    return v if re.fullmatch(r"[A-Za-z0-9._:/-]{1,96}", v) else "label-" + digest(v.encode())[:16]


def lookup_ref(ref, ram=None, request_labels=None):
    case, instance = ref["case_id"], ref["instance_id"]
    p = receipt_path(case, instance, ram)
    if not p.is_file():
        return None
    raw = p.read_bytes()
    if ref.get("sha256") and digest(raw) != ref["sha256"]:
        raise ValueError("Telemetry checksum mismatch")
    d = json.loads(raw)
    if d.get("case_id") != case or d.get("instance_id") != instance or d.get("schema_version") != 1:
        raise ValueError("Telemetry reference identity mismatch")
    wanted = request_labels if request_labels is not None else ref.get("request_labels")
    if wanted is not None:
        names = {normalize_label(x) for x in wanted}
        if not names or not names <= d["by_request_label"].keys():
            return None
        phases = {}
        totals = requests()
        for name in sorted(names):
            part = d["by_request_label"][name]
            for k, v in part["phases"].items():
                phases_add(phases, k, v["elapsed_ms"] / 1000, v["samples"], reopen_stats(v["metrics"]))
            rr = part["requests"]
            add_requests(totals, dict(rr, latency_ms=reopen_stats(rr["latency_ms"])))
        d.update(
            phases=export_phases(phases),
            requests=export_requests(totals),
            scope="selected_request_labels",
            selected_labels=sorted(names),
        )
    d.pop("by_request_label", None)
    return d


def bounded_intervals(start, end, first, streaming, prompt_ms, decode_ms, serial):
    """Intervals certainly within a phase. Unknown local/transport overhead stays unattributed."""
    if first is not None and streaming and start <= first <= end:
        return [("prefill", start, first), ("decode", first, end)], "observed_first_token"
    if serial and prompt_ms is not None and decode_ms is not None:
        p, d = prompt_ms / 1000, decode_ms / 1000
        if p >= 0 and d >= 0 and p + d <= end - start:
            possible = [("prefill", end - p - d, start + p), ("decode", end - d, start + p + d)]
            return [(k, a, b) for k, a, b in possible if b > a], "native_timing_bounds"
    return [], "unsplit_request"


class Collector:
    def __init__(self, started, pid=None):
        self.probe = Probe()
        self.probe.bind(pid)
        self.began = started
        self.last = started
        self.phase = "load"
        self.phase_start = started
        self.phases = {}
        self.requests = requests()
        self.labels = {}
        self.req = None
        self.burst = started + 1.25
        self.changed = started
        self.previous = {}
        self.recent_prefill = []
        self.overflows = 0
        self.diagnostics = {}
        self.total_reads = 0
        self.max_buckets = 0
        self.probe_time = {}
        self.cpu_start = time.thread_time()

    def warn(self, k):
        self.diagnostics[k] = self.diagnostics.get(k, 0) + 1

    def interval(self, now):
        if now < self.burst:
            return 0.2
        if self.req and self.recent_prefill and not self.req["first"]:
            expected = statistics.median(self.recent_prefill[-4:])
            if abs(now - self.req["start"] - expected) <= max(0.6, expected * 0.12):
                return 0.25
        if now - self.changed < 2:
            return 0.5
        if self.req or self.phase in ("load", "warmup", "prefill", "decode", "kernel", "request"):
            return 1.0 if now - self.changed < 10 else 2.0
        return 6.0

    def sample(self):
        at = time.monotonic()
        values = self.probe.read()
        add_stats(self.probe_time, {"read_wall_ms": stat((time.monotonic() - at) * 1000)})
        if any(
            abs(values[k] - self.previous[k]) >= threshold
            for k, threshold in [("gpu_util_pct", 18), ("vram_used_mib", 128), ("process_rss_mib", 128)]
            if k in values and k in self.previous
        ):
            self.changed = at
        a = self.last
        self.last = at
        self.previous = values
        self.total_reads += 1
        if at <= a:
            return
        m = {k: stat(v, at - a) for k, v in values.items() if math.isfinite(v)}
        if self.req:
            if a < self.req["start"]:
                return
            buckets = self.req["buckets"]
            buckets.append((a, at, 1, m))
            self.max_buckets = max(self.max_buckets, len(buckets))
            if len(buckets) >= MAX_BUCKETS:
                compact = []
                for l, r in zip(buckets[::2], buckets[1::2]):
                    merged = {}
                    add_stats(merged, l[3])
                    add_stats(merged, r[3])
                    compact.append((l[0], r[1], l[2] + r[2], merged))
                buckets[:] = compact
        elif a >= self.phase_start:
            phases_add(self.phases, self.phase, samples=1, metrics=m)

    def start(self, t, label, streaming):
        if self.req:
            self.warn("overlapping_request")
            self.end(t, {}, None, None, False)
        phases_add(self.phases, self.phase, max(0, t - self.phase_start))
        self.req = dict(start=t, label=normalize_label(label), streaming=streaming, first=None, buckets=[])
        self.burst = t + 1.25

    def end(self, t, timing, output_n, cache_n, serial, delivery=None):
        if not self.req:
            self.warn("end_without_start")
            return
        r = self.req
        self.req = None
        start = r["start"]
        end = max(start, t)
        first = r["first"]

        def number(k):
            v = timing.get(k)
            return v if isinstance(v, (int, float)) and math.isfinite(v) and v >= 0 else None

        p, d = number("prompt_ms"), number("predicted_ms")
        if output_n is None:
            output_n = number("predicted_n")
        windows, method = bounded_intervals(start, end, first, r["streaming"], p, d, serial)
        if method == "native_timing_bounds" or first is not None:
            self.recent_prefill = (self.recent_prefill + [p / 1000 if p is not None else first - start])[-4:]
        phases = {}
        for k, a, b in windows:
            phases_add(phases, k, b - a)
        remaining = max(0, end - start - sum(b - a for _, a, b in windows))
        if remaining > 1e-8 or not windows:
            phases_add(phases, "request", remaining)
        for a, b, n, metrics in r["buckets"]:
            if a < start or b > end:
                continue
            category = next((k for k, l, u in windows if a >= l and b <= u), "request")
            phases_add(phases, category, samples=n, metrics=metrics)
        for k, v in phases.items():
            phases_add(self.phases, k, v["elapsed_ms"] / 1000, v["samples"], v["metrics"])
        latency = {"e2e": stat(1000 * (end - start))}
        if first is not None:
            latency["ttft_observed"] = stat(1000 * (first - start))
        if p is not None:
            latency["prefill_native"] = stat(p)
        if d is not None:
            latency["decode_native"] = stat(d)
            if output_n is not None and output_n > 1:
                latency["tpot_native"] = stat(d / (output_n - 1))
        if method == "native_timing_bounds":
            latency["native_boundary_uncertainty"] = stat(max(0, (end - start) * 1000 - p - d))
        histograms = {}
        for key, v in latency.items():
            latency_observation(histograms, key, v[2])
        if delivery:
            add_stats(latency, delivery["latency"])
            merge_histograms(histograms, delivery["histograms"])
        one = dict(
            histograms=histograms,
            count=1,
            first_token_observed=int(first is not None),
            native_serial_count=int(method == "native_timing_bounds"),
            latency_ms=latency,
            finish_methods={method: 1},
        )
        add_requests(self.requests, one)
        label = r["label"]
        if label in self.labels or len(self.labels) < MAX_LABELS:
            by = self.labels.setdefault(label, dict(phases={}, requests=requests()))
            add_requests(by["requests"], one)
            for k, v in phases.items():
                phases_add(by["phases"], k, v["elapsed_ms"] / 1000, v["samples"], v["metrics"])
        else:
            self.overflows += 1
        self.phase = "between"
        self.phase_start = end
        self.burst = end + 0.35

    def event(self, e):
        op = e["op"]
        t = min(time.monotonic(), max(self.began, float(e["at"])))
        if op == "pid":
            self.probe.bind(int(e["pid"]))
            return
        if op == "start":
            self.start(t, e.get("label"), bool(e.get("streaming")))
            return
        if op == "first":
            if self.req and self.req["first"] is None:
                self.req["first"] = max(self.req["start"], t)
                self.burst = t + 1.25
            return
        if op == "end":
            self.end(
                t,
                e.get("timings") or {},
                e.get("output_n"),
                e.get("cache_n"),
                bool(e.get("native_serial")),
                e.get("delivery"),
            )
            return
        if op == "native":
            for src, dst in [("prompt_ms", "prefill_native_only"), ("predicted_ms", "decode_native_only")]:
                val = (e.get("timings") or {}).get(src)
                if isinstance(val, (float, int)) and math.isfinite(val) and val >= 0:
                    add_stats(self.requests["latency_ms"], {dst: stat(val)})
            return
        if op == "phase" and e.get("phase") in PHASES and not self.req:
            phases_add(self.phases, self.phase, max(0, t - self.phase_start))
            self.phase = e["phase"]
            self.phase_start = t
            self.burst = t + 1.25

    def finish(self, end):
        if self.req:
            self.warn("unfinished_request")
            self.end(end, {}, None, None, False)
        phases_add(self.phases, self.phase, max(0, end - self.phase_start))
        self.probe.close()
        return dict(
            phases=export_phases(self.phases),
            requests=export_requests(self.requests),
            by_request_label={
                k: dict(phases=export_phases(v["phases"]), requests=export_requests(v["requests"]))
                for k, v in self.labels.items()
            },
            method="adaptive_nvml_procfs",
            scope="process_lifetime",
            gpu_metrics_available=self.probe.gpu is not None,
            resource_reads=self.total_reads,
            max_buffered_buckets=self.max_buckets,
            unretained_labels=self.overflows,
            diagnostics=self.diagnostics,
            probe_cost=clean_stats(self.probe_time),
            collector_cpu_ms=round((time.thread_time() - self.cpu_start) * 1000, 3),
        )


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
