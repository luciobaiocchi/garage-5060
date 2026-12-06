"""Build and compare the pinned BF16 sparse attention kernels on an RTX 5060 Ti."""

import argparse
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
REVISION = "bd9571385781e504b8a961b0bccf3f6bf416bc43"
KERNEL = Path("src/ops/sparse_attention/sparse_attention.cu")
ORACLE = Path("tests/ops/test_sparse_attention.cpp")
SOURCES = {
    "stock.cu": "efe2796267f901faae84d054b5e97f201767e9f80a73be5f0e6897d360c495e4",
    "candidate.cu": "ce9e261824cd0170925ab8ffd0b0d8c793ceaaca2df904b926af8ab1fdb2aa6a",
    "oracle.cpp": "140722d9e947acc5037d03974a44643e77284250b89ad4441b704c500431e3a6",
}
SUPPORT = (
    "ops/common/device_tier.cu", "core/arena.cu", "core/tensor.cpp", "core/layout.cpp",
    "core/dtype.cpp", "core/device_launch.cpp", "core/device_wait.cu", "core/device.cu",
    "ops/kv_cache/append/kv_cache_append.cpp", "ops/kv_cache/append/launch.cu",
    "ops/kv_cache/append/k8v4_launch.cu", "ops/kv_cache/append/nvfp4_launch.cu",
    "ops/kv_cache/append/bf16p_launch.cu",
)


def prepare(source, work):
    git = ["git", "-C", str(source)]
    rev = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    if rev != REVISION or subprocess.check_output([*git, "status", "--porcelain", "--untracked-files=no"]):
        raise ValueError(f"Expected a clean NInfer checkout at {REVISION}")
    for path in (KERNEL, ORACLE):
        (work / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / path, work / path)
    apply = ["git", "apply", "--no-index", "--whitespace=nowarn"]
    subprocess.run([*apply, HERE / "prefill-fixture.patch"], cwd=work, check=True)
    shutil.copyfile(work / KERNEL, work / "stock.cu")
    shutil.copyfile(work / ORACLE, work / "oracle.cpp")
    subprocess.run([*apply, HERE.parent / "0001-sm120-sparse-prefill-row-addresses.patch"], cwd=work, check=True)
    aliases = ("#define sparse_softmax_attention garage_gather_attention\n"
               "#define sparse_softmax_attention_workspace_bytes garage_gather_workspace_bytes\n")
    (work / "candidate.cu").write_bytes(aliases.encode() + (work / KERNEL).read_bytes())
    for name, digest in SOURCES.items():
        if hashlib.sha256((work / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Source mismatch in {name}")


def build(source, work, cuda, cxx):
    toolkit_lib = next((p for p in (cuda / "lib64", cuda / "lib") if (p / "libcudart.so").is_file()), None)
    if toolkit_lib is None:
        raise FileNotFoundError(f"CUDA runtime development library missing from {cuda}")
    header = work / "build_info.h"
    header.write_text('#define NINFER_CUDA_ARCHITECTURES "120a"\n')
    includes = [source / p for p in ("include", "src", "tests", "third_party")]
    flags = ["-include", header, "-std=c++20", "-O2", *(f"-I{p}" for p in [*includes, cuda / "include", cuda / "include/cccl"]),
             "-DNINFER_SM8X_COMPAT=1", "-DNINFER_TIER_BLACKWELL=1", "-DNINFER_SM120_NVFP4=1", "-DNINFER_SM120_FP8=1"]
    units = [work / name for name in SOURCES] + [source / "src" / name for name in SUPPORT]
    objects = []
    for unit in units:
        obj = work / (unit.name + ".o")
        if unit.suffix == ".cu":
            args = [cuda / "bin/nvcc", "-ccbin", cxx, "-arch=sm_120a", *flags,
                    "-Xcompiler=-ffunction-sections,-fdata-sections", "--expt-relaxed-constexpr"]
        else:
            args = [cxx, *flags, "-fno-fast-math", "-ffp-contract=off", "-ffunction-sections", "-fdata-sections"]
        subprocess.run([*args, "-c", unit, "-o", obj], check=True)
        objects.append(obj)
    binary = work / "prefill"
    subprocess.run([cxx, *objects, "-Wl,--gc-sections", f"-L{toolkit_lib}", f"-L{toolkit_lib / 'stubs'}",
                    "-lcudart", "-lcuda", "-ldl", "-lpthread", "-o", binary], check=True)
    return binary, toolkit_lib


def summarize(output):
    samples = {}
    for line in output.splitlines():
        if line.startswith("TRIAL "):
            _, width, pair, arm, elapsed = line.split()
            key = int(width), int(pair), int(arm)
            value = float(elapsed)
            if key in samples or not math.isfinite(value) or value <= 0:
                raise ValueError(f"Invalid or duplicate observation {key}")
            samples[key] = value
    widths = (128, 1024, 2048)
    expected = {(width, pair, arm) for width in widths for pair in range(20) for arm in (0, 1)}
    if samples.keys() != expected or "PASS both routes" not in output.splitlines():
        raise ValueError("Missing timed pairs or numerical verification")
    result = {}
    for width in widths:
        stock = [samples[width, pair, 0] for pair in range(20)]
        candidate = [samples[width, pair, 1] for pair in range(20)]
        result[width] = {"pairs": len(stock), "stock_ms": statistics.median(stock),
                         "candidate_ms": statistics.median(candidate),
                         "median_paired_speedup": statistics.median(a / b for a, b in zip(stock, candidate))}
    return result


def has_target_device():
    # The CUDA driver uses the same visible device order as the fixture.
    try:
        driver = ctypes.CDLL("libcuda.so.1")
    except OSError:
        return False
    device = ctypes.c_int()
    name = ctypes.create_string_buffer(256)
    memory = ctypes.c_size_t()
    checks = (
        (driver.cuInit, (0,)),
        (driver.cuDeviceGet, (ctypes.byref(device), 0)),
        (driver.cuDeviceGetName, (name, len(name), device)),
        (driver.cuDeviceTotalMem_v2, (ctypes.byref(memory), device)),
    )
    return (all(function(*args) == 0 for function, args in checks)
            and b"RTX 5060 Ti" in name.value and 15 * 2**30 <= memory.value < 17 * 2**30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="clean checkout of the pinned NInfer source")
    parser.add_argument("--cuda", type=Path, default=Path(os.environ.get("CUDA_HOME", "/usr/local/cuda")))
    parser.add_argument("--cxx", default=os.environ.get("CXX", "g++"))
    args = parser.parse_args()
    if not has_target_device():
        print("Select an RTX 5060 Ti 16 GB as CUDA device 0 with CUDA_VISIBLE_DEVICES", file=sys.stderr)
        raise SystemExit(77)
    with tempfile.TemporaryDirectory(prefix="garage-5060-prefill-") as temp:
        work = Path(temp)
        source = args.source.resolve()
        prepare(source, work)
        binary, lib = build(source, work, args.cuda.resolve(), args.cxx)
        env = os.environ.copy()
        env["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, (str(lib), env.get("LD_LIBRARY_PATH"))))
        run = subprocess.run([binary, "bf16"], capture_output=True, text=True, env=env)
        if run.returncode == 77:
            print("The fixture requires a visible RTX 5060 Ti with 36 SMs", file=sys.stderr)
            raise SystemExit(77)
        if run.returncode:
            raise SystemExit(run.stderr.strip() or f"Numerical verification failed ({run.returncode})")
        print(json.dumps(summarize(run.stdout), indent=2))


if __name__ == "__main__":
    main()
