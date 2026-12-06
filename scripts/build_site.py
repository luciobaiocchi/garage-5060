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
ASSETS = (
    "style.css",
    "board.js",
    "filters.js",
    "pcb-macro.webp",
    "plex-mono.ttf",
    "plex-mono-OFL.txt",
    "silkscreen.ttf",
    "silkscreen-OFL.txt",
)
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
    columns = (
        result["model"],
        result["input"],
        result["output"],
        result["workload"],
        WEIGHT_CLASSES.get(quant, "Custom format"),
        result["engine"],
        result["objectives"],
    )
    cells = [escape(str(value)) for value in columns]
    if result["selection"] == "sole_valid_configuration":
        cells[-1] += "<small>Sole valid configuration</small>"

    recipe_url = quote(result["path"])
    cells.append(f'<a href="{recipe_url}">JSON</a>')
    contents = "".join(f"<td>{cell}</td>" for cell in cells)
    return f'<tr data-format="{escape(quant)}">{contents}</tr>'


def build(output):
    rows = sorted(catalog(), key=itemgetter("model", "input", "output", "workload", "quant"))
    source = ROOT / "site"
    template = Template((source / "index.html").read_text(encoding="utf-8"))
    html = template.substitute(
        count=len(rows),
        qwen_formats=" and ".join(WEIGHT_CLASSES[q] for q in ("UD-IQ1_S", "UD-IQ4_XS")),
        inkling_formats=" and ".join(WEIGHT_CLASSES[q] for q in ("UD-Q2_K_XL", "UD-IQ4_XS")),
        browse_target="#results" if rows else "#coverage-title",
        browse_label="Browse configurations" if rows else "Browse models",
        filters_hidden="" if rows else "hidden",
        empty_hidden="hidden" if rows else "",
        results="\n".join(map(result_row, rows)),
    )

    output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "docs/assets/garage-5060.png", output / "garage-5060.png")
    for name in ASSETS:
        shutil.copyfile(source / name, output / name)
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
