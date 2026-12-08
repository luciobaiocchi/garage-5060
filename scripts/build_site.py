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
            yield {
                "model": MODELS.get(model, model),
                "input": input_tokens,
                "output": output_tokens,
                "workload": recipe["workload"],
                "quant": quant,
                "engine": engine_name,
                "objectives": ", ".join(objectives),
                "selection": group.get("selection", ""),
                "metrics": profile.get("metrics", {}),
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
    quant = result["quant"]
    metrics = result["metrics"]
    prefill = metrics.get("prefill_tokens_per_second_p50")
    decode = metrics.get("generation_tokens_per_second_p50")
    prefill_text = "—" if prefill is None else f"{prefill:,.0f}"
    decode_text = "—" if decode is None else f"{decode:,.1f}"
    recipe_url = quote(result["path"])
    model = escape(result["model"])
    workload = escape(result["workload"])
    objectives = escape(result["objectives"])
    sole = " Sole valid configuration." if result["selection"] == "sole_valid_configuration" else ""
    return (
        f'<tr data-format="{escape(WEIGHT_CLASSES.get(quant, ""))}">'
        f'<td><details><summary>{model}</summary>'
        f'<p class="settings">{result["input"]:,} input tokens · {result["output"]:,} output tokens<br>'
        f'{workload} · {objectives}.{sole}</p></details>'
        f'<small>{escape(result["engine"])} · {escape(quant)}</small></td>'
        f'<td class="number">{prefill_text}</td><td class="number">{decode_text}</td>'
        f'<td class="recipe-col"><a href="{recipe_url}" aria-label="{model} JSON recipe">JSON</a></td></tr>'
    )


def build(output):
    rows = sorted(catalog(), key=itemgetter("model", "input", "output", "workload", "quant"))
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
