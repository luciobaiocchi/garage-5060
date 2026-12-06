# Garage 5060

Garage 5060 is a collection of reproducible configurations for running local models on a single GeForce RTX 5060 Ti 16 GB. It compares NInfer and llama.cpp on Qwen4-35B-A3B and Inkling 2 Mini. Choose a profile for faster prompt processing, faster generation, or a balance of both at the context length you use.

We also develop NInfer kernel and runtime changes for this GPU. We qualify each change against the fastest upstream setup on the same weights and fresh prompts. [Engine benchmark protocol](BENCHMARKS.md#ninfer-engine-development)

The initial Qwen4 recipe pins the NInfer runtime image and both model artifacts. The single-user throughput campaign tests fresh prompts at 8K, 32K, 64K and 128K. Its selection criteria and reproduction commands are in the [benchmark protocol](BENCHMARKS.md#long-context-selection).

## Run Qwen4

Install Python 3.11 or later, curl, Docker with NVIDIA GPU support, and a compatible NVIDIA driver. Allow at least 21 GiB for the two model files plus disk space for the runtime image. From the repository root:

```bash
python3 scripts/ninfer_profile.py fetch --models ./models
python3 scripts/ninfer_profile.py serve --models ./models --profile baseline
```

The service listens on localhost port 18084. Both profiles use an 8192-token context, GPU-resident experts, an NVMe-backed n-gram table and one concurrent request. The MTP profile enables speculative decoding.

## Replay a long-context winner

The benchmark publishes its selected profiles under `configs/recommended/`. Each JSON file covers one model, input length, output length and workload. Within that file, choose the weight quantization and the objective you care about. For example, once the Qwen4 32K ledger recipe has been published, inspect its decode winner with

```bash
recipe=configs/recommended/qwen4-32768.json
python3 scripts/replay_recommendation.py show "$recipe" --quant UD-IQ1_S --objective decode
```

The output includes the exact server arguments, runtime revision, artifact URLs and SHA-256 digests for the selected profile. It also shows which objectives share that profile. Download the listed files into one directory and use a server executable from the reported revision. For example, if the selected engine is NInfer, run

```bash
python3 scripts/replay_recommendation.py verify "$recipe" --quant UD-IQ1_S --objective decode --assets ./models
python3 scripts/replay_recommendation.py serve "$recipe" --quant UD-IQ1_S --objective decode --assets ./models --executable /path/to/ninfer-serve
```

For `llama`, supply its `llama-server` executable. `verify` checks the release archive when listed, along with every required model shard. `serve` rechecks the model files, creates any embedded device profile for the lifetime of the server and inherits the runtime environment from your shell. Set up the recorded runtime and its libraries before launching. The executable itself is supplied by the caller. For the input and output settings used to time it, see the [benchmark protocol](BENCHMARKS.md#long-context-selection).

## Compare profiles

While the server runs, open a second terminal:

```bash
mkdir -p runs
python3 scripts/bench_local_chat.py --profile baseline --output runs/baseline.jsonl
```

Stop the baseline server, start the server with `--profile mtp`, and repeat the benchmark with `--profile mtp --output runs/mtp.jsonl`. Each profile receives one warm-up and three measured repetitions per prompt. Records include answer text, token usage, time to first visible content and end-to-end latency. The streaming decode-rate estimate depends on chunk boundaries. Inspect answer quality alongside timing. These short prompts measure repeated-prompt behavior.

Use the same driver, GPU, runtime, artifact hashes and prompts when repeating the comparison. Record the repository commit with the results. For a fine-tune, also identify the base model and tokenizer revisions, training recipe, adapter or merged checkpoint hash and quantization recipe.

## Upstream

The runtime and weights retain their upstream terms. Downloads come directly from the referenced projects.

- [NInfer runtime](https://github.com/iamwavecut/ninfer-all)
- [Qwen4 model](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- [Converted model weights](https://huggingface.co/WaveCut/Qwen4-35B-A3B-UD-IQ1_S-NInfer-v3)
- [N-gram table](https://huggingface.co/WaveCut/Qwen4-35B-A3B-ngram-table-NInfer-v3)

## Benchmark website

From the repository root, run these commands to build and preview the static site.

```bash
python3 scripts/build_site.py dist
python3 -m http.server --bind 127.0.0.1 --directory dist
```

Open [the local preview](http://127.0.0.1:8000/). The homepage lists each selected
configuration from `configs/recommended/` and links to a copy of its public JSON
recipe. Before the first recipe is published, it shows the model overview and test
protocol. Use an empty output directory when building a release artifact.

The **Garage 5060 Pages** workflow builds the site on pull requests and deploys
it on pushes to `main` or manual runs from `main`. To enable publishing, select
**GitHub Actions** under **Settings → Pages → Source**.
