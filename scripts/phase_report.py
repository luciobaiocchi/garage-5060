"""Aggregate phase and latency measurements and read persisted telemetry receipts."""
import bisect
import hashlib
import json
import math
import os
from pathlib import Path
import re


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
