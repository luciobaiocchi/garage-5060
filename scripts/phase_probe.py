"""Read-only Linux process counters and NVIDIA NVML device telemetry."""

import ctypes as C
import os
from pathlib import Path
import time

MIB = 1024 * 1024
UINT = C.c_uint
U64 = C.c_ulonglong


class Utilization(C.Structure):
    _fields_ = [("gpu", UINT), ("memory", UINT)]


class Memory(C.Structure):
    _fields_ = [("total", U64), ("free", U64), ("used", U64)]


class Process(C.Structure):
    _fields_ = [("pid", UINT), ("used", U64), ("gpu_instance", UINT), ("compute_instance", UINT)]


class Nvidia:
    def __init__(self):
        self.lib = C.CDLL("libnvidia-ml.so.1")
        if self.lib.nvmlInit_v2() != 0:
            raise OSError("NVML initialization failed")
        self.device = C.c_void_p()
        if self.lib.nvmlDeviceGetHandleByIndex_v2(UINT(0), C.byref(self.device)) != 0:
            self.lib.nvmlShutdown()
            raise OSError("GPU index 0 unavailable")

    def read(self, pids):
        result = {}
        util, memory = Utilization(), Memory()
        if not self.lib.nvmlDeviceGetUtilizationRates(self.device, C.byref(util)):
            result.update(gpu_util_pct=util.gpu, gpu_mem_util_pct=util.memory)
        if not self.lib.nvmlDeviceGetMemoryInfo(self.device, C.byref(memory)):
            result["vram_used_mib"] = memory.used / MIB
        for key, name, args, divisor in (
            ("gpu_power_w", "nvmlDeviceGetPowerUsage", (), 1000),
            ("gpu_temp_c", "nvmlDeviceGetTemperature", (0,), 1),
            ("sm_clock_mhz", "nvmlDeviceGetClockInfo", (1,), 1),
            ("mem_clock_mhz", "nvmlDeviceGetClockInfo", (2,), 1),
        ):
            value = UINT()
            if not getattr(self.lib, name)(self.device, *args, C.byref(value)):
                result[key] = value.value / divisor
        query = getattr(self.lib, "nvmlDeviceGetComputeRunningProcesses_v3", None)
        if pids and query:
            capacity = UINT(16)
            entries = (Process * capacity.value)()
            if query(self.device, C.byref(capacity), entries) == 0:
                used = [e.used for e in entries[: capacity.value] if e.pid in pids]
                if all(n != (1 << 64) - 1 for n in used):
                    result["process_vram_mib"] = sum(used) / MIB
        return result

    def close(self):
        self.lib.nvmlShutdown()


def system_cpu():
    with open("/proc/stat") as stream:
        values = list(map(int, stream.readline().split()[1:9]))
    return sum(values), sum(values[3:5])


def system_memory():
    wanted = {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}
    fields = {}
    with open("/proc/meminfo") as stream:
        for line in stream:
            key, tail = line.split(":", 1)
            if key in wanted:
                fields[key] = int(tail.split()[0]) / 1024
    return dict(
        ram_used_mib=fields["MemTotal"] - fields["MemAvailable"],
        ram_available_mib=fields["MemAvailable"],
        swap_used_mib=fields["SwapTotal"] - fields["SwapFree"],
    )


def process_tree(pid):
    ticks, rss = {}, 0
    pending = [pid] if pid else []
    while pending:
        p = pending.pop()
        if p in ticks:
            continue
        root = Path("/proc") / str(p)
        try:
            fields = (root / "stat").read_text().rsplit(")", 1)[1].split()
            # starttime disambiguates PID reuse. RSS is in pages.
            ticks[p] = (int(fields[19]), int(fields[11]) + int(fields[12]))
            rss += max(0, int(fields[21]))
            pending.extend(map(int, (root / "task" / str(p) / "children").read_text().split()))
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
    return ticks, rss


class Probe:
    def __init__(self):
        try:
            self.gpu = Nvidia()
        except (AttributeError, OSError):
            self.gpu = None
        self.pid = None
        self.previous_cpu = system_cpu()
        self.previous_processes = {}
        self.previous_time = time.monotonic()
        self.tick_rate = os.sysconf("SC_CLK_TCK")
        self.page_mib = os.sysconf("SC_PAGE_SIZE") / MIB

    def bind(self, pid):
        self.pid = pid
        self.previous_processes = {}

    def read(self):
        now = time.monotonic()
        values = system_memory()
        total, idle = system_cpu()
        delta = total - self.previous_cpu[0]
        if delta > 0:
            values["system_cpu_pct"] = 100 * (1 - (idle - self.previous_cpu[1]) / delta)
        self.previous_cpu = total, idle
        ticks, rss = process_tree(self.pid)
        if ticks:
            values["process_rss_mib"] = rss * self.page_mib
            old = self.previous_processes
            common = [p for p in ticks if p in old and old[p][0] == ticks[p][0]]
            if common and now > self.previous_time:
                values["process_cpu_pct"] = (
                    sum(ticks[p][1] - old[p][1] for p in common)
                    * 100
                    / self.tick_rate
                    / (now - self.previous_time)
                )
        self.previous_processes = ticks
        self.previous_time = now
        if self.gpu:
            values.update(self.gpu.read(ticks))
        return values

    def close(self):
        if self.gpu:
            self.gpu.close()
