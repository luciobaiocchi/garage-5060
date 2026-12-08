<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/garage-woodcut-dark.png">
    <img src="docs/assets/garage-woodcut.png" width="224" alt="Garage 5060 woodblock logo with a graphics card fan and a vermilion sun">
  </picture>
</p>

# Garage 5060

Turn an RTX 5060 Ti into a home creative lab. Chat with a 35B model, compare two voices reading the same story, or turn a still image into a ten-second film. These recipes were measured on one **RTX 5060 Ti 16 GB, Ryzen 5 3600 and 16 GB of system RAM**.

[Explore the gallery and listen to the voices](https://luciobaiocchi.github.io/garage-5060/) · [Run Qwen](#run-the-initial-qwen4-profile-at-8k) · [Compare the 32K results](#verified-single-user-profiles-at-32k)

<a href="https://luciobaiocchi.github.io/garage-5060/#video"><img src="docs/assets/video/underwater.webp" width="720" alt="A white and vermilion koi swimming over a gravel bed. Open the ten-second film."></a>

*Below the surface* · Krea 2 Turbo made the opening frame. Wan 2.2 animated the koi in two passes. [Watch with water sounds](https://luciobaiocchi.github.io/garage-5060/#video) · [Watch the generation timelapse](https://luciobaiocchi.github.io/garage-5060/video/underwater-process.mp4)

## Choose a workflow

| I want to… | What ran on this machine | Try it |
| --- | --- | --- |
| Chat with a long document | Qwen4-35B-A3B generated **188.7 tok/s** with IQ1 weights and DFlash2 at 32K. Four-bit Qwen reached **47.7 tok/s** with host offload. | [Compare Qwen and Inkling](#verified-single-user-profiles-at-32k) |
| Transcribe and speak | Whisper transcribed six minutes of English in **7.45 s** on the GPU. Parakeet took **14.31 s** on the CPU and made fewer errors on the same recordings. Kokoro and Pocket TTS both synthesize on CPU. | [Listen to both voices](https://luciobaiocchi.github.io/garage-5060/#voice) · [Run the speech recipes](docs/speech.md) |
| Generate an image | Krea 2 Turbo drew the Garage woodblock in **21.5 s**. Four fixed prompts test counting, color and position, lettering, and printmaking. | [See the prints](https://luciobaiocchi.github.io/garage-5060/#images) · [Replay the prompts](docs/image-smoke.md) |
| Animate a still | Wan 2.2 TI2V-5B generated **161 frames at 832 × 480** for the underwater film above. The recipe includes the starting frame and both prompts. | [Make the film](docs/video.md) |

For a spoken assistant, all four transcription and synthesis pairings ran with Qwen resident at 8K. A warm turn on the same short recorded question took **0.61–0.71 s**, from submitting the audio file to receiving a complete spoken reply. [See the tandem measurements](docs/speech.md)

## Chat in the terminal with GRTX

Install the launcher from this repository and open its profile picker.

```bash
pipx install git+https://github.com/luciobaiocchi/garage-5060.git
grtx run chat
```

Use **Tab** to browse the models, **Enter** to choose, then pick an input length and weight quantization. Each choice shows the prefill and generation rates measured on the lab card. Confirm **Start chat** to load the selected local runtime.

The picker runs on Linux with Python 3.11+ and the standard curses module. Prepare the model weights and engine once using the linked profile guide. [Configure GRTX and model paths](docs/guides.md#interactive-terminal-chat)

## Run the initial Qwen4 profile at 8K

For a first run on Linux, install Python 3.11+, curl, Docker with NVIDIA GPU support and a compatible driver. Reserve at least 21 GiB on an NVMe drive for the two model files, plus space for the runtime image. From the repository root, run

```bash
python3 scripts/ninfer_profile.py fetch --models ./models
python3 scripts/ninfer_profile.py serve --models ./models --profile baseline
```

The server listens on `127.0.0.1:18084` and accepts one request at a time. This Docker profile uses an 8,192-token context. To reproduce the Qwen numbers in the benchmark table below, follow the [32K source-build guide](engine/ninfer/qwen4-32k.md).

## Verified single-user profiles at 32K

Each profile recovered the requested reference in two fresh chats. Each chat used about 32,768 input tokens and generated 128 tokens. The table shows median throughput for one user. The two Qwen rows change both the weights and the engine.

| Model and weights | Engine and KV cache | Prefill (tok/s) | Generation (tok/s) | Reproduce |
| --- | --- | ---: | ---: | --- |
| Qwen4-35B-A3B · UD-IQ1_S | NInfer upstream · DFlash2 · BF16 | 4,075 | 188.7 | [Build and run](engine/ninfer/qwen4-32k.md) · [Recipe](configs/recommended/qwen4-32768-chat-audit.json) |
| Qwen4-35B-A3B · UD-IQ4_XS | llama.cpp · Q8_0 | 480 | 47.7 | [Build and run](docs/qwen4-iq4.md) · [Recipe](configs/recommended/qwen4-iq4-32768-chat-audit.json) |
| Inkling 2 Mini · UD-IQ4_XS | llama.cpp · Q8_0 | 1,168 | 48.7 | [Set up the runtime](docs/guides.md#run-inkling-at-32k) · [Recipe](configs/recommended/inkling-32768-native-chat-audit.json) |

Qwen’s native prompt processing took 8.04 s at IQ1 and 68.32 s at IQ4. Its buffered client did not record time to first token. Inkling took 28.18 s to return the first visible token with the thinking-channel opener suppressed for short answers. [Measurement protocol](BENCHMARKS.md#resource-use-and-latency-by-phase)

At **128K**, the same NInfer profile recovered both references from 131,061 and 131,056 fresh input tokens. It read each document in about **35 seconds**, then generated at a median **177.4 tok/s**. Four-bit Qwen on llama.cpp generated at **28.6 tok/s** on the same documents. [Replay IQ1 at 128K](engine/ninfer/qwen4-32k.md#replay-at-128k) · [Replay IQ4 at 128K](docs/qwen4-iq4.md#replay-the-128k-comparison)

For higher-precision Qwen weights, the [four-bit coding profile](docs/qwen4-iq4.md) runs UD-IQ4_XS in llama.cpp with an 8K context and host offload.

## Replay a long-context winner

Inspect a recipe to see its server flags, runtime revision, artifact URLs and SHA-256 digests. This command works before downloading the weights.

```bash
recipe=configs/recommended/qwen4-32768-chat-audit.json
python3 scripts/replay_recommendation.py show "$recipe" --quant UD-IQ1_S --objective balanced
```

The [run guide](docs/guides.md) covers weight verification, runtime setup and launch commands for both models.

## Compare profiles

Garage maintains a set of experimental NInfer CUDA patches. The 188.7 tok/s Qwen result above uses upstream NInfer. The patch notes include separate kernel timings and the procedure for comparing full-model runs on the same weights and fresh prompts. [CUDA patches](engine/ninfer/README.md) · [Measurement protocol](BENCHMARKS.md#ninfer-engine-development) · [Compare the 8K Docker profiles](docs/guides.md#compare-the-8k-docker-profiles)

## Roadmap

The next coding milestone is a local harness scored by issues resolved and time to a passing patch. For voice, the next target is latency from the end of a spoken question to the first audible reply. [Roadmap](ROADMAP.md) · [Model shortlist](docs/model-shortlist.md)

## Benchmark website

The static site renders the published recipes and serves the image, audio and video examples. [Build and preview it locally](docs/guides.md#build-the-benchmark-website)

## Upstream

The runtimes and weights retain their upstream terms. Downloads come directly from the referenced projects. [NInfer](https://github.com/iamwavecut/ninfer-all) · [llama.cpp build used for Inkling](https://github.com/unslothai/llama.cpp) · [Qwen4](https://huggingface.co/Qwen/Qwen4-35B-A3B) · [Converted Qwen weights](https://huggingface.co/WaveCut/Qwen4-35B-A3B-UD-IQ1_S-NInfer-v3) · [Qwen n-gram table](https://huggingface.co/WaveCut/Qwen4-35B-A3B-ngram-table-NInfer-v3) · [Inkling weights](https://huggingface.co/unsloth/Inkling-2-Mini-GGUF)
