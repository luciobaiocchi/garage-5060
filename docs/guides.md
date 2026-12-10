# Run and compare profiles

Run the commands below from the repository root. Files under `configs/recommended/` specify the exact weights, runtime, launch settings and workload used for a published result.

<a id="run-a-model-with-grtx"></a>
## Run a model with GRX

On Linux with Python 3.11+, create a virtual environment and install [GRX from PyPI](https://pypi.org/project/grx/). If you already have an active environment, skip the first two lines.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install grx
grx run
```

With uv, run `uvx grx run` in an isolated environment. For a persistent install with pipx, use `pipx install grx`. If you used the earlier `grtx` command, GRX reads your saved theme and existing `GRTX_*` paths. New `GRX_*` settings take precedence.

In a terminal, `grx run` opens the full-screen mode selector. Press a number (1–6), or use the arrows and Enter. A direct command such as `grx run chat` opens that mode with the same navigation bar. Press **Ctrl+G, then 1–6**, use **F1–F6**, or click a mode in the top bar. The highlighted tab is active and underlined tabs have an open session. Open **Settings** with **F7**, **Ctrl+G, 7**, or `grx run settings`. Choose **Light · Paper** or **Dark · Ink** and press Enter. The workspace and open terminal sessions change together. Esc returns to your previous view. GRX remembers the choice in `$XDG_CONFIG_HOME/grx/appearance` (by default `~/.config/grx/appearance`).

Switching modes keeps prompts, transcripts and jobs in place. A running model can still occupy VRAM while you look at another mode. Use `/quit` to release the chat server, or **Ctrl+Q** to close the whole workspace. After a job finishes, its output stays visible and **Enter** runs it again. File prompts support Tab completion. Fully specified media commands also work from scripts and pipes.

| Command | Input → result | Prepare once |
| --- | --- | --- |
| `grx run chat` | Messages → streaming Qwen or Inkling replies | [Chat engines and weights](#interactive-terminal-chat) |
| `grx run stt` | English WAV or FLAC → transcript in the terminal | [Parakeet or Whisper](speech.md) |
| `grx run tts` | English text → WAV with Kokoro or Pocket | [CPU speech environment](speech.md) |
| `grx run image` | Prompt → Krea 2 Turbo PNG | [Build sd-cli](image-smoke.md#replay-a-prompt-on-the-rtx-5060-ti) |
| `grx run video` (experimental) | Still + prompt → Wan 2.2 MP4, or 33 ordered depth frames + prompt → VACE MP4 | [Wan 2.2 and FFmpeg](video.md) · [VACE depth workflow](../experiments/pi-blender/) |
| `grx run audio` | Sound description → AudioLDM ambience WAV | [AudioLDM environment](video.md#under-the-cherry-tree--river-ambience) |

When weights are missing, choose the download review in the interactive picker. GRX shows the destination, remaining download size, free disk space and reusable files. Confirm to fetch the selected model with curl and verify its SHA-256 digests. Interrupted transfers resume. Krea and VACE can reuse their shared VAE across the standard image and video folders. Engines and Python inference environments are installed separately using the linked guides. Media weights default to `models/speech`, `models/images`, `models/video` and `models/audioldm-s-full-v2` under the current directory. Set `GRX_MODELS` to put these directories on another drive, or pass `--assets` for one run. For VACE, place the 1.3B GGUF, UMT5 encoder and Wan 2.1 VAE together in the video weights directory.

GRX launches each engine in its own process. For speech or ambience, activate the Python environment from its guide, or set `GRX_SPEECH_PYTHON` or `GRX_AUDIO_PYTHON` to that environment’s Python executable. For images and video, GRX checks the documented local build and then `sd-cli` on PATH. Set `GRX_SD_CLI` to use another build. Example after setup:

```bash
grx run tts --model kokoro --text "The garage is open." --output greeting.wav
grx run stt --model parakeet --input greeting.wav
```

## Interactive terminal chat

[Install GRX](#run-a-model-with-grx) and prepare the weights and runtime for the chat profile you want to launch.

```bash
grx run chat
```

From a source checkout, `./scripts/grx run chat` runs the same picker directly. Set any previously configured `GRF_*` shell variables under their new `GRX_*` names.

Tab or the up/down arrows move the highlight. Shift-Tab goes to the previous option. Enter selects and Esc goes back. Choose a model, input target and quantization, then confirm **Start chat**. The preview shows medians from the published single-user benchmarks. Prompt content, hardware and output length can change the rates in your own conversation.

Prepare the [NInfer weights and build](../engine/ninfer/qwen4-32k.md), the [llama.cpp IQ4 Qwen profile](qwen4-iq4.md), or [Inkling](#run-inkling-at-32k) for the model you want to use. The defaults look for weights in `models/`, including the documented Qwen `models/iq4/UD-IQ4_XS/` layout, and the executable in `qwen4-sm120a/`, `models/llama-runtime/`, or on PATH. An alternate installation can pass `--assets DIR --executable PATH` after `grx run chat`. For persistent per-engine paths set `GRX_NINFER_ASSETS`, `GRX_NINFER_BIN`, `GRX_LLAMA_ASSETS` or `GRX_LLAMA_BIN` in your shell. Both loaders inherit the runtime library environment from their setup guides.

The launcher verifies the selected weights and starts the server on the loopback address in its recipe. Type a message and press Enter to stream the response in the terminal. Use `/new` to clear the conversation and `/quit` or Ctrl-C to release the server and its GPU memory.

### Use Pi for local chat

Install the Pi version used by the Blender pilot with Node 22.19+ and `npm install -g @earendil-works/pi-coding-agent@1.8.0`. Run `grx run chat --client pi`, or choose **Pi terminal** when the picker finds Pi. For a private installation, set `GRX_PI` to the executable. GRX starts the selected chat server, discovers its model ID, opens Pi on the loopback endpoint and releases the server on exit. This chat mode uses a temporary Pi configuration and session with tools disabled. The [Blender pilot](../experiments/pi-blender/) enables its own scoped tools. [Pi local providers](https://docs.pi.dev/latest/models)

## Run the initial Qwen4 profile at 8K

For a first run on Linux, install Python 3.11+, curl, Docker with NVIDIA GPU support and a compatible driver. Reserve at least 21 GiB on an NVMe drive for the two model files, plus space for the runtime image. From the repository root, run

```bash
python3 scripts/ninfer_profile.py fetch --models ./models
python3 scripts/ninfer_profile.py serve --models ./models --profile baseline
```

The server listens on `127.0.0.1:18084` and accepts one request at a time. This Docker profile uses an 8,192-token context. To reproduce the Qwen numbers in the published 32K measurements, follow the [32K source-build guide](../engine/ninfer/qwen4-32k.md).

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

Both Docker profiles keep experts on the GPU and use an NVMe-backed n-gram table. Start the baseline server with the [8K quick start](#run-the-initial-qwen4-profile-at-8k). In a second terminal, run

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

Open [the local preview](http://127.0.0.1:8000/). The chat page lists each selected configuration and links to a copy of its public JSON recipe. Use an empty output directory when building a release artifact.

The [Garage 5060 Pages workflow](../.github/workflows/pages.yml) builds the site on pull requests and deploys it on pushes to `main` or manual runs from `main`. To enable publishing, choose **GitHub Actions** under **Settings → Pages → Source**.
