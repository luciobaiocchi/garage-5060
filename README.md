<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/garage-woodcut-dark.png">
    <img src="docs/assets/garage-woodcut.png" width="224" alt="Garage 5060 woodblock logo with a graphics card fan and a vermilion sun">
  </picture>
</p>

# Garage 5060

Run a creative lab on one **RTX 5060 Ti 16 GB**. Direct a paper boat through a Japanese gate with local Qwen, compare two voices reading the same story, or chat with a 128K document in your terminal. The recipes and measurements come from one card paired with a Ryzen 5 3600 and 16 GB of system RAM.

[Watch the split-screen](https://luciobaiocchi.github.io/garage-5060/video.html#torii) · [Install GRTX](#chat-in-the-terminal-with-grtx) · [Choose a workflow](#choose-a-workflow) · [Compare chat benchmarks](#verified-single-user-profiles-at-32k)

**Model categories** · [Chat](https://luciobaiocchi.github.io/garage-5060/chat.html) · [Images](https://luciobaiocchi.github.io/garage-5060/images.html) · [Video](https://luciobaiocchi.github.io/garage-5060/video.html) · [Speech to text](https://luciobaiocchi.github.io/garage-5060/transcription.html) · [Text to speech](https://luciobaiocchi.github.io/garage-5060/speech.html)

## Through the torii

*Bring a paper boat in from the left. Let it slip behind a gatepost, emerge through the opening and turn towards the camera.*

[![Synchronized animation. Left, the ivory boat crosses a simple Blender scene. Right, it follows the same route through Wan’s Japanese garden.](docs/assets/video/torii-preview.webp)](https://luciobaiocchi.github.io/garage-5060/video.html#torii)

At **1.9 seconds**, the left post almost hides the boat. At **4 seconds**, it crosses between the posts. Scrub the two views together to see where Wan follows the motion and where the paper folds change. [Open the interactive comparison](https://luciobaiocchi.github.io/garage-5060/video.html#torii)

| Who made the shot | What they did |
| --- | --- |
| **Local Qwen4-35B-A3B IQ4, running in Pi** | Chose five waypoints from a brief with no coordinates. Pi exposed a single staging tool, `stage_boat`, so Qwen could describe the route in one call. |
| **Blender on the CPU** | A script animated the boat in a prepared scene and measured visibility and clearance along the path. The supervisor supplied the set and camera, corrected one waypoint near the left post and supplied the final video prompt. |
| **Wan 2.1 VACE 1.3B Q8_0** | After Qwen released the GPU, Wan received 129 depth frames from Blender and the prompt. It generated the reflections and wake in a single take. The colour view on the left shows the staging. |

Wan generated **640 × 384 at 16 fps**. Generation and H.264 encoding took **7 min 03 s** and whole-card memory peaked at **12.8 GiB**. The shot runs through the experimental Pi harness. The GRTX terminal picker below launches chat profiles.

[How the tools and skill work](https://luciobaiocchi.github.io/garage-5060/video.html#directing-tools) · [Replay the shot](https://github.com/luciobaiocchi/garage-5060/tree/1f0e0d7ddfdbd647303e1656e0c3e0a10933f69c/experiments/pi-blender/torii) · [See the paired skill trial](https://github.com/luciobaiocchi/garage-5060/blob/1f0e0d7ddfdbd647303e1656e0c3e0a10933f69c/docs/research/pi-blender-results.md#eight-seconds-through-a-torii) · [Download the 720p split-screen](https://luciobaiocchi.github.io/garage-5060/video/garage-5060-through-the-torii.mp4)

In the [ten-second spring edit](https://luciobaiocchi.github.io/garage-5060/video.html#cherry-tree), a Krea reference gives Wan flowering branches and water reflections. The split-screen credits its 33 generated frames and 128 interpolated frames. [Download the spring version for sharing](https://luciobaiocchi.github.io/garage-5060/video/garage-5060-cherry-tree.mp4)

## Chat in the terminal with GRTX

On Linux with Python 3.11+, install the launcher from GitHub and open the picker.

```bash
pipx install git+https://github.com/luciobaiocchi/garage-5060.git
grtx run chat
```

Choose **model → input length → quantization** with **Tab** and **Enter**. As you browse, GRTX shows how fast each profile read the prompt and generated the reply on the lab card. To start a chat, set up the weights and engine for your chosen profile once, then select **Start chat**. [Model downloads and runtime setup](docs/guides.md#interactive-terminal-chat)

<details>
<summary>Inside the picker · Qwen at 128K</summary>

```text
GRTX   /   GARAGE 5060   /   CHAT
Qwen4-35B-A3B  /  128K  /  UD-IQ1_S

4/4   Launch
  > Start chat

RTX 5060 Ti 16 GB  /  measured medians
128K  UD-IQ1_S  3,779 read / 177.4 gen tok/s
NInfer (upstream SM120a)
Prompt processing: 34.69 s
```

These medians come from two fresh chats, each with about 131,000 input tokens and 128 generated tokens. [Reproduce the 128K run](engine/ninfer/qwen4-32k.md#replay-at-128k)

</details>

<a href="https://luciobaiocchi.github.io/garage-5060/video.html#video"><img src="docs/assets/video/underwater.webp" width="720" alt="A white and vermilion koi swimming over a gravel bed. Open the ten-second film."></a>

*Below the surface* · Krea 2 Turbo made the opening frame. Wan 2.2 animated the koi in two passes. [Watch with water sounds](https://luciobaiocchi.github.io/garage-5060/video.html#video) · [Watch the generation timelapse](https://luciobaiocchi.github.io/garage-5060/video/underwater-process.mp4)

## Choose a workflow

| I want to… | What ran on this machine | Try it |
| --- | --- | --- |
| Chat with a long document | Qwen4-35B-A3B generated **188.7 tok/s** with IQ1 weights and DFlash2 at 32K. Four-bit Qwen reached **47.7 tok/s** with host offload. | [Compare Qwen and Inkling](#verified-single-user-profiles-at-32k) |
| Transcribe and speak | Whisper transcribed six minutes of English in **7.45 s** on the GPU. Parakeet took **14.31 s** on the CPU and made fewer errors on the same recordings. Kokoro and Pocket TTS both synthesize on CPU. | [Listen to both voices](https://luciobaiocchi.github.io/garage-5060/speech.html#voice) · [Run the speech recipes](docs/speech.md) |
| Generate an image | Krea 2 Turbo drew the Garage woodblock in **21.5 s**. Four fixed prompts test counting, color and position, lettering, and printmaking. | [See the prints](https://luciobaiocchi.github.io/garage-5060/images.html) · [Replay the prompts](docs/image-smoke.md) |
| Direct a moving subject | Local Qwen staged a boat passage in Blender through Pi. Wan followed the depth guide on the same GPU. | [Watch the synchronized shot](https://luciobaiocchi.github.io/garage-5060/video.html#torii) |
| Animate a still | Wan 2.2 TI2V-5B generated **161 frames at 832 × 480** for the underwater film above. The recipe includes the starting frame and both prompts. | [Make the film](docs/video.md) |

For a spoken assistant, all four transcription and synthesis pairings ran with Qwen resident at 8K. A warm turn on the same short recorded question took **0.61–0.71 s**, from submitting the audio file to receiving a complete spoken reply. [See the tandem measurements](docs/speech.md)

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
