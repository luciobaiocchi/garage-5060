"""Build the Garage 5060 site from the public benchmark recipes."""

import argparse
from html import escape
import json
from operator import itemgetter
from pathlib import Path
import shutil
from string import Template
from urllib.parse import quote

from replay_recommendation import select

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ("style.css", "filters.js")
OBJECTIVES = ("prefill", "decode", "balanced")
MODELS = {"qwen4": "Qwen4-35B-A3B", "inkling": "Inkling 2 Mini"}
ENGINES = {"llama": "llama.cpp", "ninfer": "NInfer"}
WEIGHT_CLASSES = {
    "UD-IQ1_S": "1-bit",
    "UD-Q2_K_XL": "2-bit",
    "UD-IQ4_XS": "4-bit",
}


def recipe_profiles(path):
    recipe = json.loads(path.read_text(encoding="utf-8"))
    model = recipe["model"]
    input_tokens = recipe["prompt_tokens_target"]
    output_tokens = recipe["completion_tokens"]
    if any(type(n) is not int or n <= 0 for n in (input_tokens, output_tokens)):
        raise ValueError("token budgets must be positive integers")

    if not recipe["quantizations"]:
        raise ValueError("expected at least one quantization")

    for quant, group in recipe["quantizations"].items():
        expected = group.get("qualified_objectives", list(OBJECTIVES))
        if (not isinstance(expected, list) or not expected or
                len(set(expected)) != len(expected) or not set(expected) <= set(OBJECTIVES)):
            raise ValueError(f"invalid qualified objectives for {quant}")
        for objective in expected:
            select(recipe, quant, objective)

        for profile in group["profiles"]:
            objectives = profile["objectives"]
            if not isinstance(objectives, list) or not objectives:
                raise ValueError("expected a nonempty list of profile objectives")
            if not set(objectives) <= set(expected) or len(objectives) != len(set(objectives)):
                raise ValueError(f"invalid objectives for {quant}: {objectives!r}")

            cfg = profile["configuration"]
            engine = cfg["engine"]
            engine_name = ENGINES.get(engine, engine)
            if cfg.get("source_build", {}).get("layout") == "ninfer-shared-cuda13":
                if cfg["source_build"].get("source_state") == "unmodified":
                    engine_name += " (upstream SM120a)"
                else:
                    engine_name += " (Garage fork)"
            verification = profile.get("verification", recipe.get("verification", {}))
            measurement = recipe.get("measurement", {})
            documents = measurement.get("documents", [])
            inputs = verification.get("prompt_tokens", [d["prompt_tokens"] for d in documents])
            metrics = profile.get("metrics", {})
            yield {
                "model": MODELS.get(model, model),
                "input": input_tokens,
                "output": output_tokens,
                "workload": recipe["workload"],
                "quant": quant,
                "engine": engine_name,
                "objectives": ", ".join(objectives),
                "selection": group.get("selection", ""),
                "metrics": metrics,
                "inputs": inputs,
                "requests": verification.get("measured_requests", len(inputs)),
                "passes": verification.get("documents_passing", verification.get("correct_markers",
                                            measurement.get("quality", {}).get("correct"))),
                "prompt_seconds": metrics.get("native_prompt_seconds_p50", verification.get("native_prompt_seconds_p50")),
                "flags": cfg.get("args", []),
                "telemetry": verification.get("phase_telemetry", measurement.get("phase_telemetry", {})),
                "path": path.relative_to(ROOT).as_posix(),
            }


def catalog():
    recipes = ROOT / "configs/recommended"
    for path in sorted(recipes.rglob("*.json")):
        try:
            if not path.resolve().is_relative_to(recipes):
                raise ValueError("recipe points outside the public recipe directory")
            yield from recipe_profiles(path)
        except (TypeError, AttributeError, KeyError, ValueError) as exc:
            raise ValueError(f"{path.relative_to(ROOT)}: {exc}") from exc


def result_row(result):
    metrics = result["metrics"]
    target = result["input"]
    size = f"{target // 1024}K" if target % 1024 == 0 else f"{target:,}"
    title = f'{escape(result["model"])} · {size}'
    flags = result["flags"]

    def flag(name):
        return flags[flags.index(name) + 1] if name in flags else None

    config = [escape(result["engine"]), escape(result["quant"])]
    draft = flag("--spec")
    if draft:
        config.append("DFlash2" if draft == "dflash2" else escape(draft))
    cache = flag("--kv-dtype") or flag("-ctk")
    if cache:
        config.append(f"{escape(cache.upper())} KV")

    inputs = result["inputs"]
    facts = []
    if inputs:
        counts = " and ".join(f"{n:,}" for n in inputs)
        facts.append(f"{counts} input tokens · {result['output']} output tokens per request")
    capacity = flag("--max-context") or flag("-c")
    if capacity:
        facts.append(f"{int(capacity):,} configured positions")
    if result["passes"] is not None and inputs:
        facts.append(f"{result['passes']}/{len(inputs)} documents passed retrieval · {result['requests']} scored requests")
    ttft = metrics.get("first_visible_content_seconds_p50")
    if ttft is not None:
        facts.append(f"{ttft:.2f} s to first visible token (client median)")
    else:
        facts.append("Client time to first visible token unavailable")
    peaks = [result["telemetry"].get(phase, {}).get("vram_used_mib", {}).get("peak")
             for phase in ("prefill", "decode")]
    observed = [value for value in peaks if value is not None]
    if observed:
        facts.append(f"{max(observed) / 1024:.2f} GiB peak sampled GPU memory across prefill and generation")
    facts.append(f'Workload · {escape(result["workload"])} · {escape(result["objectives"])} objective')
    if result["selection"] == "sole_valid_configuration":
        facts.append("Sole qualifying configuration in this comparison")
    settings = "".join(f"<li>{fact}</li>" for fact in facts)
    path = quote(result["path"])
    prefill = metrics.get("prefill_tokens_per_second_p50")
    decode = metrics.get("generation_tokens_per_second_p50")
    seconds = result["prompt_seconds"]
    duration = '<small aria-label="Prompt time unavailable">—</small>' if seconds is None else f"<small>{seconds:,.2f} s</small>"
    prefill_text = "—" if prefill is None else f"{prefill:,.1f}"
    decode_text = "—" if decode is None else f"{decode:,.1f}"
    return (
        f'<tr data-input="{target}" data-format="{escape(WEIGHT_CLASSES.get(result["quant"], ""))}">'
        f'<td><details><summary>{title}<small>{" · ".join(config)}</small></summary>'
        f'<ul class="settings">{settings}</ul>'
        f'<a class="recipe-link" href="{path}">Download JSON recipe</a></details></td>'
        f'<td class="number">{prefill_text}{duration}</td>'
        f'<td class="number">{decode_text}</td></tr>'
    )


def build(output):
    rows = sorted(catalog(), key=itemgetter("input", "model", "output", "workload", "quant"))
    source = ROOT / "site"
    template = Template((source / "index.html").read_text(encoding="utf-8"))
    html = template.substitute(
        listening_text=escape((ROOT / "docs/assets/speech/listening.txt").read_text(encoding="utf-8").strip()),
        filters_hidden="" if rows else "hidden",
        empty_hidden="hidden" if rows else "",
        results="\n".join(map(result_row, rows)),
    )

    output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "docs/assets/garage-woodcut.png", output / "garage-woodcut.png")
    for name in ASSETS:
        shutil.copyfile(source / name, output / name)
    gallery = output / "images"
    gallery.mkdir(exist_ok=True)
    for case in ("print", "count", "binding", "type", "garage-5060"):
        preview = ROOT / "docs/assets/images/krea" / f"{case}.webp"
        shutil.copyfile(preview, gallery / preview.name)
    video = output / "video"
    video.mkdir(exist_ok=True)
    for name in ("koi.mp4", "koi-water.mp4", "koi.webp", "koi-process.mp4",
                 "underwater.mp4", "underwater-water.mp4", "underwater.webp", "underwater-process.mp4"):
        shutil.copyfile(ROOT / "docs/assets/video" / name, video / name)
    audio = output / "audio"
    audio.mkdir(exist_ok=True)
    for voice in ("kokoro", "pocket", "kokoro-story", "pocket-story"):
        src = ROOT / "docs/assets/speech" / f"{voice}.wav"
        shutil.copyfile(src, audio / src.name)
    for relative_path in sorted({row["path"] for row in rows}):
        destination = output / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative_path, destination)
    (output / "index.html").write_text(html, encoding="utf-8")
    print(f"Built {len(rows)} benchmark profiles in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="directory for the static website")
    build(parser.parse_args().output)
