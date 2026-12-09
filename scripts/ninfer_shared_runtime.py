"""Build and verify a selected upstream NInfer shared runtime."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

LAYOUT = "ninfer-shared-cuda13"
RUNTIME = Path("backends/cuda13/libninfer-runtime.so")
ARCH = RUNTIME.parent / "architectures.txt"
PROFILE = "nvidia-application-profile.json"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checksum(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(data).hexdigest()


def descriptor(source):
    signed = {k:v for k,v in source.items() if k != "recipe_sha256"}
    check(source["layout"] == LAYOUT and checksum(signed) == source["recipe_sha256"], "Source recipe checksum mismatch")
    check(source["runtime"] == RUNTIME.as_posix() and source["target"] == "ninfer-serve", "Unexpected NInfer runtime layout")
    archive = source["release_archive"]
    check(Path(archive["file"]).name == archive["file"] and archive["file"].endswith(".tar.gz.001"), "Invalid archive filename")
    check(source.get("source_state") == "unmodified" and source["candidate_revision"] == source["revision"]
          and re.fullmatch(r"[a-f0-9]{40}", source["revision"])
          and re.fullmatch(r"[a-f0-9]{40}", source["source_tree"]), "Expected a pinned unmodified upstream tree")
    libs = source["shared_dependencies"]
    check(bool(libs) and all(Path(name).name == name and ".so" in name and name != RUNTIME.name and
                            re.fullmatch(r"[a-f0-9]{64}", value) for name, value in libs.items()), "Invalid CUDA dependency manifest")
    return signed


def components(root, source):
    descriptor(source)
    binary = root / "ninfer-serve"
    runtime = root / RUNTIME
    check((root / ARCH).read_text().split() == ["120a"], "Backend architecture metadata mismatch")
    check(digest(root / PROFILE) == source["application_profile_sha256"], "NVIDIA application profile checksum mismatch")
    actual = {f.name for f in runtime.parent.iterdir() if ".so" in f.name}
    check(actual == set(source["shared_dependencies"]) | {RUNTIME.name}, "Unexpected or missing CUDA shared library")
    for name, expected in source["shared_dependencies"].items():
        check(digest(runtime.parent / name) == expected, "CUDA dependency checksum mismatch for " + name)
    return digest(binary), digest(runtime)


def verified_executable(source, executable):
    found = shutil.which(executable)
    check(found is not None, f"Source-built executable not found: {executable}")
    path = Path(found).resolve(strict=True)
    check(path.name == "ninfer-serve", "The NVIDIA application rule requires the executable name ninfer-serve")
    binary_hash, runtime_hash = components(path.parent, source)
    if (binary_hash, runtime_hash) != (source["tested_binary_sha256"], source["tested_runtime_sha256"]):
        receipt = Path(str(path) + ".garage-build.json")
        check(receipt.is_file(), f"Launcher/runtime pair differs from the measured build. See {source['build_guide']}")
        local = json.loads(receipt.read_text())
        required = {"schema":1, "recipe_sha256":source["recipe_sha256"], "source_tree":source["source_tree"],
                    "binary_sha256":binary_hash, "runtime_sha256":runtime_hash}
        check(all(local.get(k) == v for k,v in required.items()) and isinstance(local.get("toolchain"), dict) and
              all(local["toolchain"].get(k) for k in ("nvcc", "cxx", "cmake")),
              "Local build receipt does not match the executable, CUDA runtime and source recipe")
    return str(path)


def launch(source, executable, args, working):
    """Use the verified portable CUDA libraries and the release application profile for just this process."""
    root = Path(executable).resolve().parent
    profile = root / PROFILE
    check(digest(profile) == source["application_profile_sha256"], "NVIDIA application profile checksum mismatch")
    nv = Path(working) / "nvidia-profile-home"
    rules = nv / "nvidia-application-profiles-rc.d"
    rules.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(profile, rules / "50-ninfer")
    user_nv = Path.home() / ".nv"
    user_nv.mkdir(mode=0o700, exist_ok=True)
    cmd = ["bwrap", "--dev-bind", "/", "/", "--bind", str(nv), str(user_nv)]
    compat = os.environ.get("GARAGE_NINFER_COMPAT_LIBDIR")
    if compat:
        for name, expected in source["tested_compat_libraries"].items():
            src = (Path(compat) / name).resolve(strict=True)
            dest = (Path("/usr/lib/x86_64-linux-gnu") / name).resolve(strict=True)
            check(digest(src) == expected, f"Compatibility library mismatch: {name}")
            cmd.extend(["--ro-bind", str(src), str(dest)])
    env = dict(os.environ, LD_LIBRARY_PATH=str(root / RUNTIME.parent), __GL_APPLICATION_PROFILE="1")
    env.pop("LD_PRELOAD", None)
    return [*cmd, "--", *args], env


def run(argv, cwd, env=None):
    subprocess.run(argv, cwd=cwd, env=env, check=True)


def git(source, *args):
    return subprocess.check_output(["git", "-C", source, *args], text=True).strip()


def installed_payload(source, src, cuda, directory=None):
    """The installed CUDA runtime is usable only with the same contents as the official release."""
    if directory is not None:
        roots = [Path(directory).resolve(strict=True)]
    else:
        roots = [cuda/'targets/x86_64-linux/lib', cuda/'lib64', cuda/'lib']
    profile = src/'scripts'/PROFILE
    check(digest(profile) == source['application_profile_sha256'], 'Pinned source NVIDIA application profile differs')
    files = {}
    for name, expected in source['shared_dependencies'].items():
        matching = next((p.resolve() for p in (root/name for root in roots) if p.is_file() and digest(p) == expected), None)
        check(matching is not None, f'Missing checksum-matched {name} in the CUDA installation. Specify --cuda-runtime-dir or --archive.')
        files[name] = matching
    return profile, files


def build(spec_file, archive, work, destination, source_repo=None, jobs=2, runtime_dir=None):
    """Create the local receipt only for the launcher and backend emitted by this build."""
    spec_file = Path(spec_file).resolve(strict=True)
    recipe = json.loads(spec_file.read_text())
    sources = [p["configuration"]["source_build"] for group in recipe["quantizations"].values()
               for p in group["profiles"] if p["configuration"].get("source_build", {}).get("layout") == LAYOUT]
    check(len(sources) == 1, "Select a recipe containing one upstream CUDA source build")
    source = sources[0]
    descriptor(source)
    release = source["release_archive"]
    if archive is not None:
        check(runtime_dir is None, "Choose one dependency source")
        archive = Path(archive).resolve(strict=True)
        check(archive.stat().st_size == release["bytes"] and digest(archive) == release["sha256"], "Release archive checksum mismatch")
    work = Path(work).resolve()
    destination = Path(destination).resolve()
    check(jobs >= 1 and not work.exists() and not destination.exists(), "Use new work/output directories and a positive job count")
    work.mkdir(parents=True)
    src, obj = work / "source", work / "build"
    run(["git", "clone", "--no-checkout", str(source_repo or source["repository"]), str(src)], work)
    git(src, "checkout", "--detach", source["revision"])
    check(git(src, "rev-parse", "HEAD") == source["revision"], "Unexpected upstream revision")
    check(git(src, "write-tree") == source["source_tree"], "Upstream tree differs from the benchmark")
    opts = ["-D" + item for item in source["cmake_definitions"]]
    cuda = Path(os.environ["CUDAToolkit_ROOT"]).resolve(strict=True)
    installed = installed_payload(source, src, cuda, runtime_dir) if archive is None else None
    gcc = shutil.which("gcc-13")
    cxx = shutil.which("g++-13")
    check(gcc and cxx, "GCC and G++ 13 are required")
    nvcc = cuda / "bin/nvcc"
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="", NINFER_VERSION=release["version"])
    for key in ("NINFER_BUILD_ID", "CFLAGS", "CPPFLAGS", "CXXFLAGS", "CUDAFLAGS", "LDFLAGS",
                "NVCC_PREPEND_FLAGS", "NVCC_APPEND_FLAGS", "CMAKE_TOOLCHAIN_FILE"):
        env.pop(key, None)
    def version(argv):
        return subprocess.check_output(argv, env=env, text=True).strip()
    versions = {"nvcc":version([nvcc,"--version"]), "cxx":version([cxx,"-dumpfullversion"]),
                "cmake":version(["cmake","--version"]).splitlines()[0]}
    check(source["compiler"]["nvcc_build"] in versions["nvcc"] and versions["cxx"] == source["compiler"]["gcc"],
          "Compiler versions differ from the selected build")
    run(["bash", src/"scripts/fetch-media-sources.sh"], src, env)
    run(["cmake", "-S", src, "-B", obj, "-G", "Ninja", *opts, f"-DCUDAToolkit_ROOT={cuda}",
         f"-DCMAKE_CUDA_COMPILER={nvcc}", f"-DCMAKE_C_COMPILER={gcc}", f"-DCMAKE_CXX_COMPILER={cxx}",
         f"-DCMAKE_CUDA_HOST_COMPILER={cxx}"], work, env)
    run(["cmake", "--build", obj, "--parallel", str(jobs), "--target", "ninfer-serve"], work, env)
    check(git(src,"diff","--name-only") == "" and git(src,"write-tree") == source["source_tree"],
          "Upstream source tree changed during compilation")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".garage-shared-", dir=destination.parent) as temp:
        staging = Path(temp)
        package = staging / "runtime"
        (package / RUNTIME.parent).mkdir(parents=True)
        for name in (Path("ninfer-serve"), RUNTIME, ARCH):
            shutil.copy2(obj / "portable" / name, package / name)
        if installed is not None:
            profile, libraries = installed
            shutil.copy2(profile, package/PROFILE)
            if (src / "LICENSE").is_file():
                shutil.copy2(src / "LICENSE", package / "LICENSE")
            for name, path in libraries.items():
                (package/RUNTIME.parent/name).symlink_to(path)
        else:
            archive_root = release["file"].removesuffix(".tar.gz.001")
            deps = {PROFILE, *(str(RUNTIME.parent/n) for n in source["shared_dependencies"])}
            found = set()
            with tarfile.open(archive, "r|gz") as tg:
                for member in tg:
                    path = Path(member.name)
                    if not member.isfile() or not path.parts or path.parts[0] != archive_root or ".." in path.parts:
                        continue
                    rel = path.relative_to(archive_root).as_posix()
                    notice = (len(path.parts) == 2 and (path.name == "LICENSE" or path.name.startswith("LICENSE-")))
                    if rel not in deps and not notice and rel != str(RUNTIME.parent / "NVIDIA-CUDA-EULA.txt"):
                        continue
                    check(rel not in found, "Duplicate file in official release")
                    with tg.extractfile(member) as inp, (package/rel).open("wb") as out:
                        shutil.copyfileobj(inp, out, length=4<<20)
                    found.add(rel)
            check(deps <= found, "A required profile or dependency is absent from the archive")
        binary_hash, runtime_hash = components(package, source)
        receipt = {"schema":1, "recipe_sha256":source["recipe_sha256"], "source_tree":source["source_tree"],
                   "binary_sha256":binary_hash, "runtime_sha256":runtime_hash, "toolchain":versions}
        (package/"ninfer-serve.garage-build.json").write_text(json.dumps(receipt, sort_keys=True, indent=2)+"\n")
        verified_executable(source, str(package/"ninfer-serve"))
        package.rename(destination)
    return destination / "ninfer-serve"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("spec", type=Path, help="build.json published alongside route.patch")
    deps = p.add_mutually_exclusive_group()
    deps.add_argument("--archive", type=Path, help="original checksum-matched CUDA release volume")
    deps.add_argument("--cuda-runtime-dir", type=Path, help="directory of installed CUDA shared libraries, defaults to toolkit lib directories")
    p.add_argument("--work", required=True, type=Path, help="new directory for the checkout and compiler cache")
    p.add_argument("--output", required=True, type=Path, help="new directory for the verified portable runtime")
    p.add_argument("--source", type=Path, help="optional existing clone containing the pinned upstream commit")
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    print(build(a.spec, a.archive, a.work, a.output, a.source, a.jobs, a.cuda_runtime_dir))
