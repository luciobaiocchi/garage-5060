<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/garage-woodcut-dark.png">
    <img src="docs/assets/garage-woodcut.png" width="160" alt="Garage 5060 woodblock logo with a graphics card fan and a vermilion sun">
  </picture>
</p>

# Garage 5060

**The goal is simple: push the limits of what you can run locally on an RTX 5060 Ti with 16 GB of VRAM.**

Garage 5060 is an opinionated collection of models for chat, speech and images. I pick a few per category and test which engines and settings get the most out of this card. Open GRX and pick what you want to make. The terminal runs the model with its tested settings and shows measured speeds for chat profiles before you load them.

[Explore the benchmarks](https://luciobaiocchi.github.io/garage-5060/chat.html#results) · [Browse the image gallery](https://luciobaiocchi.github.io/garage-5060/images.html) · [Find a recipe](docs/README.md)

## Run a model with GRX

Install [GRX from PyPI](https://pypi.org/project/grx/) in a Python 3.11+ virtual environment on Linux, then open the task picker.

```bash
pip install grx
grx run
```

Choose a mode in the center, or press **Ctrl+G** followed by **1–6** to switch modes without losing your place. Already know the task? `grx run image` opens Krea directly. Use `grx list` to see every option. Each engine has a one-time setup. [Weights, runtimes and CLI examples](docs/guides.md#run-a-model-with-grx)

<a id="run-the-initial-qwen4-profile-at-8k"></a>
For the baseline Docker server, follow the [8K quick start](docs/guides.md#run-the-initial-qwen4-profile-at-8k).

## How the models feel so far

My ratings from using these models on this workstation. The benchmark numbers follow below.

| What I tested | My rating | My take |
| --- | ---: | --- |
| Audio quality | 7/10 | The CPU voices are clear. I’d like the pauses and emphasis to sound more natural over a whole paragraph. |
| Speech to text | 9/10 | Parakeet made fewer mistakes on the English recordings I tested, and it leaves the GPU free for chat. |
| LLM speed and quality | 8/10 | IQ1 makes long documents feel surprisingly responsive. I like having a four-bit option for coding, even with the drop in speed. |
| Image generation | 9.5/10 | Krea’s bicycle print is my standout. The carved lines came through beautifully, though lettering still needs a second look. |
| Video generation (experimental) | 6/10 | The boat follows its route, but the paper folds soften in some takes and the reflections still give the water away. |

## Verified single-user profiles at 32K

Each row is the median of two fresh retrieval chats with about 32,768 input tokens and 128 generated tokens. All three profiles recovered the reference both times.

| Model | Engine | Prefill (tok/s) | Generation (tok/s) |
| --- | --- | ---: | ---: |
| [Qwen4-35B-A3B · IQ1_S](engine/ninfer/qwen4-32k.md) | Upstream NInfer · DFlash2 · BF16 KV | 4,075 | **188.7** |
| [Qwen4-35B-A3B · IQ4_XS](docs/qwen4-iq4.md) | llama.cpp · Q8_0 KV · host offload | 480 | **47.7** |
| [Inkling 2 Mini · IQ4_XS](docs/guides.md#run-inkling-at-32k) | llama.cpp · Q8_0 KV | 1,168 | **48.7** |

The Qwen rows change both precision and runtime. At 128K, the upstream NInfer profile read the document in about 35 seconds and generated at **177.4 tok/s**. Garage’s experimental CUDA patches have their own measurements. [128K replay](engine/ninfer/qwen4-32k.md#replay-at-128k) · [Measurement protocol](BENCHMARKS.md) · [CUDA patches](engine/ninfer/README.md)

## More from the same workstation

- **Images.** Krea 2 Turbo rendered the Garage woodblock in 21.5 seconds. Four fixed prompts test lettering, counting, spatial relationships and printmaking. [Gallery](https://luciobaiocchi.github.io/garage-5060/images.html) · [Prompts and settings](docs/image-smoke.md)
- **Speech.** Compare Whisper and Parakeet on the same English recordings, or listen to Kokoro and Pocket TTS read the same story. Both voices run on the CPU while Qwen occupies the GPU. [Listen](https://luciobaiocchi.github.io/garage-5060/speech.html#voice) · [Replay the voice pipeline](docs/speech.md)

## Experimental video

Video generation is on hold. I’d skip it on this card for now. The clips and recipes below document the experiments.

[![Blender staging on the left and the generated torii shot on the right. Open the interactive comparison.](docs/assets/video/torii-preview.webp)](https://luciobaiocchi.github.io/garage-5060/video.html#torii)

In this eight-second study, watch the bow disappear behind the left post at 1.9 seconds. Local Qwen chose five waypoints through a Pi tool. The supervisor supplied the set, camera and appearance prompt, and corrected one waypoint. Blender and Wan followed the revised path. [Inspect the staging tool](experiments/pi-blender/torii/plan.ts) · [Replay the study](experiments/pi-blender/torii/)

[Watch the film with sound](https://luciobaiocchi.github.io/garage-5060/video.html#cherry-tree) · [Compare the takes](https://luciobaiocchi.github.io/garage-5060/video.html#studies-title) · [Replay the recipes](docs/video.md)

[Lab guide](docs/README.md) · [Roadmap](ROADMAP.md) · [Model shortlist](docs/model-shortlist.md)
