"""Build the Garage 5060 site from the public benchmark recipes."""

import argparse
from html import escape
from operator import itemgetter
from pathlib import Path
import shutil
from string import Template
from urllib.parse import quote

from chat_catalog import ROOT, catalog

ASSETS = ("style.css", "filters.js", "copy-commands.js", "shot-cues.js")
WEIGHT_CLASSES = {
    "UD-IQ1_S": "1-bit",
    "UD-Q2_K_XL": "2-bit",
    "UD-IQ4_XS": "4-bit",
}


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
                 "underwater.mp4", "underwater-water.mp4", "underwater.webp", "underwater-process.mp4",
                 "torii-comparison.mp4", "torii.mp4", "torii-poster.webp", "garage-5060-through-the-torii.mp4"):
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
