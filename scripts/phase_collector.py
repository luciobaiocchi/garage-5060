"""Adapt Linux resource sampling to the current inference phase."""
import math
import statistics
import time

from phase_probe import Probe
from phase_report import (
    add_requests, add_stats, bounded_intervals, clean_stats, export_phases, export_requests,
    latency_observation, merge_histograms, normalize_label, phases_add, requests, stat,
)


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
                for left, right in zip(buckets[::2], buckets[1::2]):
                    merged = {}
                    add_stats(merged, left[3])
                    add_stats(merged, right[3])
                    compact.append((left[0], right[1], left[2] + right[2], merged))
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
            category = next((name for name, lo, hi in windows if a >= lo and b <= hi), "request")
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
