# Garage 5060 lab guide

| What do you want to reproduce? | Start here |
| --- | --- |
| Run any supported model | [GRTX task picker and CLI](guides.md#run-a-model-with-grtx) |
| Launch a chat profile | [GRTX, model files and runtime setup](guides.md#interactive-terminal-chat) |
| Measure a fresh long prompt | [Benchmark protocol](../BENCHMARKS.md) · [Selected JSON recipes](../configs/recommended/) · [IQ4 and host offload](qwen4-iq4.md) |
| Modify NInfer kernels | [Build the CUDA patches and compare with upstream](../engine/ninfer/README.md) |
| Transcribe, speak or chain both with chat | [Speech models, samples and latency](speech.md) |
| Generate the same image twice | [Krea weights, seeds, prompts and scoring criteria](image-smoke.md) |
| Direct a shot in Blender | [Pi tools and skills](../experiments/pi-blender/) · [Stage and render the boat](../experiments/pi-blender/torii/) · [Motion experiments](research/motion-sampling.md) |
| Try experimental video or add sound to a film | [Wan and AudioLDM recipes](video.md) |
| Edit the public gallery | [Page templates](../site/) · [Build and preview](guides.md#build-the-benchmark-website) |

The [terminal application](../src/grtx/) owns navigation, the model catalog and job dispatch. Engine-specific workers live in [scripts](../scripts/) and can also run independently. The [configs](../configs/) directory holds the inputs used by the [run and benchmark scripts](../scripts/). GRTX and the static site both read the selected chat profiles through the same [catalog loader](../scripts/chat_catalog.py). The Blender harness has its own dependencies and can be run from its experiment directory.

## Run the checks

From the repository root on Linux with Python 3.11 or newer:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e . build ruff==0.17.6
ruff check .
python -m unittest discover -s tests -v
```

The tests drive the TUI, render the site, replay local chat streams and exercise media jobs with stand-in engines. They run without model downloads. The wheel has a separate smoke test to catch files that work in a checkout but go missing during packaging:

```sh
work=$(mktemp -d)
python -m build --outdir "$work/dist"
python -m venv "$work/installed"
"$work/installed/bin/pip" install "$work"/dist/*.whl
"$work/installed/bin/python" -I tests/check_install.py
```

GitHub Actions runs the suite on Python 3.11, 3.12 and the latest stable Python 3. Pages publishes after the suite, package checks and site build pass. For changes to kernels, model settings or performance claims, use the [workstation benchmark protocol](../BENCHMARKS.md).
