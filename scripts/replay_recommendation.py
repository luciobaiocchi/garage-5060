"""Inspect, verify or run one published Garage 5060 throughput profile."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def select(doc, quant, objective):
    groups = doc["quantizations"]
    if quant not in groups:
        raise ValueError(f"Unknown quantization {quant!r}. Available: {', '.join(sorted(groups))}")
    matches = [p for p in groups[quant]["profiles"] if objective in p["objectives"]]
    if len(matches) != 1:
        raise ValueError(f"Expected one {objective!r} profile for {quant}, found {len(matches)}")
    return matches[0]


def required_artifacts(cfg, catalog):
    names = set()
    for arg in cfg["args"]:
        if arg in catalog or arg.endswith((".gguf", ".ninfer", ".basalt")):
            names.add(arg)
            shard = re.fullmatch(r"(.+)-00001-of-(\d{5})\.gguf", arg)
            if shard:
                total = shard[2]
                names.update(f"{shard[1]}-{n:05}-of-{total}.gguf" for n in range(2, int(total) + 1))
    if cfg.get("runtime_archive"):
        names.add(cfg["runtime_archive"])
    elif cfg["engine"] == "llama":
        names.update(name for name in catalog if name.endswith(".tar.gz"))
    for name in names:
        if Path(name).name != name or name not in catalog:
            raise ValueError(f"Missing artifact metadata or invalid file name: {name}")
    return {name: catalog[name] for name in sorted(names)}


def verify(assets, files):
    for name, metadata in files.items():
        path = assets / name
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != metadata["sha256"]:
            raise ValueError(f"SHA-256 mismatch for {path}")


def is_upstream_cuda_build(source):
    return source.get("layout") == "ninfer-shared-cuda13" and source.get("source_state") == "unmodified"


def verified_source_executable(source, executable):
    if is_upstream_cuda_build(source):
        from ninfer_shared_runtime import verified_executable
        return verified_executable(source, executable)
    resolved = shutil.which(executable)
    if resolved is None:
        raise ValueError(f"Source-built executable not found: {executable}")
    path = Path(resolved).resolve(strict=True)
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != source["tested_binary_sha256"]:
        receipt = Path(str(path) + ".garage-build.json")
        if not receipt.is_file() or json.loads(receipt.read_text()) != {
            "recipe_sha256": source["recipe_sha256"], "binary_sha256": digest
        }:
            raise ValueError(f"Executable does not match the tested build or a local build receipt. See {source['build_guide']}")
    return str(path)


def verify_source_patch(source, recipe):
    if is_upstream_cuda_build(source):
        from ninfer_shared_runtime import descriptor
        descriptor(source)
        return
    rel = Path(source["patch"])
    if rel.is_absolute() or ".." in rel.parts or rel.parts[:1] != ("patches",):
        raise ValueError("Invalid source patch path")
    for parent in recipe.resolve().parents:
        patch = parent / rel
        if patch.is_file() and patch.resolve().is_relative_to(parent / "patches"):
            verify(parent, {str(rel): {"sha256": source["patch_sha256"]}})
            return
    raise ValueError(f"Source patch missing from the recipe checkout: {rel}")


def serve(cfg, assets, files, executable):
    args = [str(assets / arg) if arg in files else arg for arg in cfg["args"]]
    with tempfile.TemporaryDirectory(prefix="garage-5060-") as work:
        if "--device-profile-path" in args:
            i = args.index("--device-profile-path") + 1
            if (i >= len(args) or args[i] != cfg["device_profile_file"]
                    or not isinstance(cfg["device_profile"], dict)):
                raise ValueError("Invalid embedded device profile")
            path = Path(work) / "device-profile.json"
            path.write_text(json.dumps(cfg["device_profile"]))
            args[i] = str(path)
        if cfg.get("allowed_cpus"):
            args = ["taskset", "-c", cfg["allowed_cpus"], executable, *args]
        else:
            args = [executable, *args]
        source = cfg.get("source_build", {})
        if is_upstream_cuda_build(source):
            from ninfer_shared_runtime import launch
            args, env = launch(source, executable, args, work)
            return subprocess.run(args, env=env).returncode
        return subprocess.run(args).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("show", "verify", "serve"))
    parser.add_argument("recipe", type=Path, help="published JSON under configs/recommended")
    parser.add_argument("--quant", required=True, help="weight quantization, e.g. UD-IQ1_S")
    parser.add_argument("--objective", required=True, choices=("prefill", "decode", "balanced"))
    parser.add_argument("--assets", type=Path, default=Path("models"), help="directory with the pinned files")
    parser.add_argument("--executable", help="path or command for the recorded engine")
    args = parser.parse_args()
    if args.action == "serve" and not args.executable:
        parser.error("serve requires --executable")
    try:
        doc = json.loads(args.recipe.read_text())
        profile = select(doc, args.quant, args.objective)
        cfg = profile["configuration"]
        files = required_artifacts(cfg, doc["artifacts"])
        if args.action == "show":
            info = {key: doc[key] for key in ("model", "prompt_tokens_target", "completion_tokens", "workload")}
            selection = doc["quantizations"][args.quant].get("selection")
            if selection:
                info["selection"] = selection
            print(json.dumps({**info, **profile, "artifacts": files}, indent=2))
            return 0
        assets = args.assets.resolve()
        source = cfg.get("source_build")
        if source:
            verify_source_patch(source, args.recipe)
            if args.action == "serve" or (args.executable and is_upstream_cuda_build(source)):
                args.executable = verified_source_executable(source, args.executable)
        if args.action == "verify":
            verify(assets, files)
            print(f"Verified {len(files)} artifacts")
            return 0
        # The user provides the runtime executable. A release archive can also be
        # checked with 'verify', but is not needed to launch an installed server.
        verify(assets, {n: v for n, v in files.items() if not n.endswith(".tar.gz")})
        return serve(cfg, assets, files, args.executable)
    except (OSError, KeyError, ValueError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
