"""Read verified chat profiles for the Garage terminal and benchmark site."""
import json
from pathlib import Path

from replay_recommendation import select

ROOT = Path(__file__).resolve().parents[1]
OBJECTIVES = ("prefill", "decode", "balanced")
MODELS = {"qwen4": "Qwen4-35B-A3B", "inkling": "Inkling 2 Mini"}
ENGINES = {"llama": "llama.cpp", "ninfer": "NInfer"}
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
                "model_id": model,
                "engine_id": engine,
                "objective": objectives[0],
                "guide": recipe.get("guide", "docs/guides.md"),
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
