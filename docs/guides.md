# Run and compare profiles

Run the commands below from the repository root. Files under `configs/recommended/` specify the exact weights, runtime, launch settings and workload used for a published result.

## Run Qwen4 at 32K

The [Qwen4 build and replay guide](../engine/ninfer/qwen4-32k.md) covers weight conversion, the pinned NInfer source build, the shared CUDA backend and the retrieval check. Follow its runtime environment setup before launching the server. With the prepared files under `./models` and the measured runtime available, the general replay commands are

```bash
recipe=configs/recommended/qwen4-32768-chat-audit.json
python3 scripts/replay_recommendation.py show "$recipe" --quant UD-IQ1_S --objective balanced
python3 scripts/replay_recommendation.py verify "$recipe" --quant UD-IQ1_S --objective balanced --assets ./models
python3 scripts/replay_recommendation.py serve "$recipe" --quant UD-IQ1_S --objective balanced --assets ./models --executable "$PWD/qwen4-sm120a/ninfer-serve"
```

Use the executable path produced by the source build. The replay tool inherits the runtime environment from your shell, verifies the files again and creates any embedded device profile for the lifetime of the server. [Long-context selection protocol](../BENCHMARKS.md#long-context-selection)

## Run Inkling at 32K

Inspect the pinned model and runtime artifacts first.

```bash
recipe=configs/recommended/inkling-32768-native-chat-audit.json
python3 scripts/replay_recommendation.py show "$recipe" --quant UD-IQ4_XS --objective balanced
```

Download the listed GGUF and runtime archive to `./models`. Use the extraction and executable-hash commands in the [recipe](../configs/recommended/inkling-32768-native-chat-audit.json) to prepare `models/llama-runtime/llama-server`. Then run

```bash
python3 scripts/replay_recommendation.py verify "$recipe" --quant UD-IQ4_XS --objective balanced --assets ./models
LD_LIBRARY_PATH="$PWD/models/llama-runtime:${LD_LIBRARY_PATH:-}" python3 scripts/replay_recommendation.py serve "$recipe" --quant UD-IQ4_XS --objective balanced --assets ./models --executable "$PWD/models/llama-runtime/llama-server"
```

## Compare the 8K Docker profiles

Both Docker profiles keep experts on the GPU and use an NVMe-backed n-gram table. Start the baseline server with the [8K quick start](../README.md#run-the-initial-qwen4-profile-at-8k). In a second terminal, run

```bash
mkdir -p runs
python3 scripts/bench_local_chat.py --profile baseline --output runs/baseline.jsonl
```

Stop the baseline server and start the MTP profile, which enables speculative decoding.

```bash
python3 scripts/ninfer_profile.py serve --models ./models --profile mtp
```

In the second terminal, run

```bash
python3 scripts/bench_local_chat.py --profile mtp --output runs/mtp.jsonl
```

The client performs one warm-up and three measured repetitions per short prompt. It records answer text, token usage, time to first visible content and end-to-end latency. The streaming decode-rate estimate depends on chunk boundaries. Inspect answer quality alongside timing. These prompts measure repeated-prompt behavior.

Record the repository commit and match the GPU, driver, runtime, artifact hashes and prompts when repeating the comparison. For a fine-tune, also identify the base model and tokenizer revisions, training recipe, adapter or merged checkpoint hash and quantization recipe.

## Build the benchmark website

```bash
python3 scripts/build_site.py dist
python3 -m http.server --bind 127.0.0.1 --directory dist
```

Open [the local preview](http://127.0.0.1:8000/). The homepage lists each selected configuration and links to a copy of its public JSON recipe. Use an empty output directory when building a release artifact.

The [Garage 5060 Pages workflow](../.github/workflows/pages.yml) builds the site on pull requests and deploys it on pushes to `main` or manual runs from `main`. To enable publishing, choose **GitHub Actions** under **Settings → Pages → Source**.
