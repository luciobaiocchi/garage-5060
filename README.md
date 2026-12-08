<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/garage-woodcut-dark.png">
    <img src="docs/assets/garage-woodcut.png" width="320" alt="Garage 5060 woodblock logo with a graphics card fan and a vermilion sun">
  </picture>
</p>

# Garage 5060

Run local models on a single GeForce RTX 5060 Ti with 16 GB of VRAM. Each Garage 5060 recipe identifies the exact weights, engine revision, launch settings and benchmark used on that card. The verified chat profiles run Qwen4 with NInfer and Inkling 2 Mini with llama.cpp. Voice profiles cover English file transcription and speech synthesis.

[Browse the benchmark site](https://luciobaiocchi.github.io/garage-5060/) · [Run Qwen4 at 8K](#run-the-initial-qwen4-profile-at-8k) · [Reproduce a 32K result](#verified-single-user-profiles-at-32k) · [Explore the CUDA patches](engine/ninfer/README.md) · [Roadmap](ROADMAP.md)

## Verified single-user profiles at 32K

Each model retrieved the requested reference in two independent chats with about 32,768 fresh input tokens and 128 generated tokens. Rates are medians on one card.

| Model and weights | Engine and KV cache | Prefill (tok/s) | Generation (tok/s) | Reproduce |
| --- | --- | ---: | ---: | --- |
| Qwen4-35B-A3B · UD-IQ1_S | NInfer upstream · DFlash2 · BF16 | 4,075 | 188.7 | [Build and run](engine/ninfer/qwen4-32k.md) · [Recipe](configs/recommended/qwen4-32768-chat-audit.json) |
| Qwen4-35B-A3B · UD-IQ4_XS | llama.cpp · Q8_0 | 480 | 47.7 | [Build and run](docs/qwen4-iq4.md) · [Recipe](configs/recommended/qwen4-iq4-32768-chat-audit.json) |
| Inkling 2 Mini · UD-IQ4_XS | llama.cpp · Q8_0 | 1,168 | 48.7 | [Set up the runtime](docs/guides.md#run-inkling-at-32k) · [Recipe](configs/recommended/inkling-32768-native-chat-audit.json) |

Qwen’s native prompt processing took 8.04 s at IQ1 and 68.32 s at IQ4. Its buffered client did not record time to first token. Inkling took 28.18 s to return the first visible token with the thinking-channel opener suppressed for short answers. [Measurement protocol](BENCHMARKS.md#resource-use-and-latency-by-phase)

For higher-precision Qwen weights, the [four-bit coding profile](docs/qwen4-iq4.md) runs UD-IQ4_XS in llama.cpp with an 8K context and host offload.

## Local speech

Whisper large-v3-turbo transcribed six minutes of English speech in 7.45 seconds on the GPU. Parakeet took 14.31 seconds on the CPU and made 18 word errors versus Whisper’s 29 across 943 reference words. With Qwen resident at 8K, all four STT/TTS pairs transcribed the same short question and returned a spoken answer. A complete warm turn took 0.61–0.71 seconds, depending on the pair. [Run the voice profiles and replay the measurements](docs/speech.md)

## Run the initial Qwen4 profile at 8K

For a first run on Linux, install Python 3.11+, curl, Docker with NVIDIA GPU support and a compatible driver. Reserve at least 21 GiB on an NVMe drive for the two model files, plus space for the runtime image. From the repository root, run

```bash
python3 scripts/ninfer_profile.py fetch --models ./models
python3 scripts/ninfer_profile.py serve --models ./models --profile baseline
```

The server listens on `127.0.0.1:18084` and accepts one request at a time. This Docker profile uses an 8,192-token context. To reproduce the Qwen numbers in the table, follow the [32K source-build guide](engine/ninfer/qwen4-32k.md).

## Image and video generation

The Krea 2 Turbo profile uses four fixed prompts for object count, spatial relationships, lettering and a two-color linocut. [Smoke tests and setup](docs/image-smoke.md)

Wan 2.2 TI2V-5B animates a vermilion koi in a Japanese woodblock print from a Krea 2 Turbo still. [Watch the clip](https://luciobaiocchi.github.io/garage-5060/#video) · [Replay the prompt](docs/video.md)

## Replay a long-context winner

Inspect a recipe to see its server flags, runtime revision, artifact URLs and SHA-256 digests. This command works before downloading the weights.

```bash
recipe=configs/recommended/qwen4-32768-chat-audit.json
python3 scripts/replay_recommendation.py show "$recipe" --quant UD-IQ1_S --objective balanced
```

The [run guide](docs/guides.md) covers weight verification, runtime setup and launch commands for both models.

## Compare profiles

Garage also develops NInfer kernel and runtime patches for this card. Changes are measured against upstream on identical weights and fresh prompts. The published Qwen profile uses the unmodified upstream engine. [CUDA patches and kernel benchmark](engine/ninfer/README.md) · [Full-model comparison protocol](BENCHMARKS.md#ninfer-engine-development) · [Compare the 8K Docker profiles](docs/guides.md#compare-the-8k-docker-profiles)

## Roadmap

The next milestone is a local coding harness measured by issues resolved and time to a passing patch. The next media tests cover streaming speech and image generation with Krea 2 Turbo. The shortlist also covers video, personal archives, assistant tools and exploratory scientific workloads. [Roadmap](ROADMAP.md) · [Model shortlist and market evidence](docs/model-shortlist.md)

## Benchmark website

Build the static site to browse the selected configurations and their downloadable recipes. [Build and preview](docs/guides.md#build-the-benchmark-website)

## Upstream

The runtimes and weights retain their upstream terms. Downloads come directly from the referenced projects. [NInfer](https://github.com/iamwavecut/ninfer-all) · [llama.cpp build used for Inkling](https://github.com/unslothai/llama.cpp) · [Qwen4](https://huggingface.co/Qwen/Qwen4-35B-A3B) · [Converted Qwen weights](https://huggingface.co/WaveCut/Qwen4-35B-A3B-UD-IQ1_S-NInfer-v3) · [Qwen n-gram table](https://huggingface.co/WaveCut/Qwen4-35B-A3B-ngram-table-NInfer-v3) · [Inkling weights](https://huggingface.co/unsloth/Inkling-2-Mini-GGUF)
