# Qwen4-35B-A3B on a single RTX 5060 Ti 16 GB

The selected configuration runs the IQ1_S target and Q8_0 DFlash2 draft component with BF16 KV, a 4,096-token prefill chunk, four draft tokens and a draft confidence floor of 0.7. It enables the reduced draft LM head. The server comes from the **unmodified upstream NInfer revision** `bd9571385781e504b8a961b0bccf3f6bf416bc43`, compiled for SM120a with the shared CUDA 13 backend. [Configuration and SHA-256 manifest](../../configs/recommended/qwen4-32768-chat-audit.json)

Two independent 32K chat inputs each requested 128 greedy output tokens. Both passed marker retrieval on each of two fresh server launches, with zero cached input tokens and the NVIDIA application profile active at P0. Across four requests, median prefill was **4,075.45 tokens/s**, median generation was **188.69 tokens/s**, and the median native prompt phase took **8.0378 s**. The client used buffered completions, so client-observed time to first token is unavailable. The comparison covered this recipe, a single user and one card. The preset promotion threshold required a 3% speedup in both trial orders for at least one phase. The comparison retained the upstream build.

## Prepare the weights

Use Linux x86-64, Python 3.12, Git and curl. These commands start in the Garage 5060 checkout. The converter needs the original files and space to write the 11.39 GB combined model. The disk-resident n-gram table occupies another 11.52 GB.

```bash
python3.12 -m venv .venv-qwen
source .venv-qwen/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu'
python -m pip install 'numpy==2.5.4' 'safetensors==0.8.0' 'gguf==0.19.0'
python scripts/prepare_qwen4_dflash2.py --assets ./models --converter ./qwen4-converter
```

The preparation script fetches the base model, DFlash2 configuration, draft weights and table from pinned revisions. It checks every input and the complete generated file. The JSON includes the exact converter commit, command, file hashes and deterministic model identifier.

## Build the measured source configuration

Use the CUDA **13.4.3** Toolkit, a compatible NVIDIA driver, GCC/G++ **13.3.0**, CMake, Ninja, bubblewrap, make, Meson, NASM, pkg-config and the zlib development headers. The measurement used CMake 3.28.3 and Ninja 1.11.1. Upstream pins the FFmpeg, dav1d and Mbed TLS sources. The helper builds the launcher and CUDA shared backend, verifies the source tree, and checks the CUDA runtime, cuBLAS and cuBLASLt against the measured SHA-256 values.

```bash
recipe=configs/recommended/qwen4-32768-chat-audit.json
export CUDAToolkit_ROOT=/usr/local/cuda-13.4
python scripts/ninfer_shared_runtime.py "$recipe" \
  --work ./qwen4-source-build --output ./qwen4-sm120a --jobs 2
```

The exact three CUDA libraries are also available in the pinned Linux/amd64 upstream image. To use it as the runtime dependency source, extract the libraries on the host with Docker and pass `--cuda-runtime-dir ./qwen4-cuda` to the build command above.

```bash
image=ghcr.io/iamwavecut/ninfer-all@sha256:e2ed26cdd92a352a7f3eeb7a2c1ae06764b8af9339c7ef7ca4743c6b06e7e4f8
container_id=$(docker create --platform linux/amd64 "$image")
mkdir -p qwen4-cuda
for lib in libcudart.so.13 libcublas.so.13 libcublasLt.so.13; do
  docker cp -L "$container_id:/opt/ninfer/multi/backends/cuda13/$lib" "qwen4-cuda/$lib"
done
docker rm "$container_id"
```

If the matching CUDA libraries live outside the toolkit, add `--cuda-runtime-dir /path/to/cuda/libraries`. An existing official CUDA dependency volume can also be supplied with `--archive /path/to/volume.001`; its filename, size, source workflow and checksum are in the recipe. Local compiler paths and build metadata can change the binary hashes. The helper records the local launcher and library together after it verifies the source and build. The measured launcher SHA-256 is `a1b991be158c83bef18bd5881c3a89ae63c1ae930c996abda7711c6873173c74` and the measured `libninfer-runtime.so` SHA-256 is `95a220b0461685814b330f7b0b278d18d8a109f78aa70c041f683e2fcf3b09e5`.

## Verify and serve

```bash
python scripts/replay_recommendation.py verify "$recipe" --quant UD-IQ1_S \
  --objective balanced --assets ./models --executable ./qwen4-sm120a/ninfer-serve
python scripts/replay_recommendation.py serve "$recipe" --quant UD-IQ1_S \
  --objective balanced --assets ./models --executable ./qwen4-sm120a/ninfer-serve
```

Serving uses the verified NVIDIA P0 application profile in a per-process mount namespace and loads the matching CUDA libraries. The test used the Debian 13 glibc runtime in that namespace. If needed, set `GARAGE_NINFER_COMPAT_LIBDIR` to a trusted Debian runtime's `usr/lib/x86_64-linux-gnu` directory. Its required library hashes are in the recipe. The server listens on `127.0.0.1:18087`.

## Replay the two measured prompts

With the server running, use a second terminal in the same checkout.

```bash
python scripts/bench_qwen4_focus.py
```

The client performs a short warm-up, rebuilds the two rendered chat documents, checks their token IDs, and requests 128 fresh greedy tokens from each. It verifies both the retrieval marker and the exact generated IDs before printing native phase medians. Restarting the server and running the client again reproduces the two independent upstream launches in the published comparison.

## Replay at 128K

The same IQ1_S weights, BF16 cache, 4,096-token prefill chunk and DFlash2 settings served two fresh documents of **131,061 and 131,056 input tokens**. The server reserved 131,328 positions to leave room for the reply. Each document produced 128 greedy tokens and the correct reference with zero prompt tokens reused. One server launch yielded median **3,778.58 tok/s prefill**, **177.40 tok/s generation**, and **34.69 s** in the native prompt phase. Peak sampled total GPU memory was **14.78 GiB**. Decode was brief enough for only one sample wholly inside that phase. [128K recipe and phase measurements](../../configs/recommended/qwen4-131072-chat-audit.json)

Use the build and weights above. Start the server in one terminal and run the client in another from the same checkout.

```bash
recipe=configs/recommended/qwen4-131072-chat-audit.json
python scripts/replay_recommendation.py serve "$recipe" --quant UD-IQ1_S \
  --objective balanced --assets ./models --executable ./qwen4-sm120a/ninfer-serve
```

```bash
python scripts/bench_qwen4_focus.py --recipe configs/recommended/qwen4-131072-chat-audit.json
```
