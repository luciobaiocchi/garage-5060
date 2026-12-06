# NInfer engine changes for the RTX 5060 Ti

The [RTX 4090 project](https://github.com/spk-c/ninfer-all-rtx4090/tree/def05de11bb11ba2c46da375f480ef5d7f663fd0) maintains its own NInfer fork for Ada SM89. Garage 5060 uses the common upstream NInfer runtime as its base and builds CUDA kernels for Blackwell SM120a.

These development patches target [upstream NInfer release 2026-12-06.2](https://github.com/iamwavecut/ninfer-all/releases/tag/2026-12-06.2). The SM120 sparse prefill kernel computes the physical KV row addresses for a tile once and reuses them when loading keys and values. The change applies to the paged BF16 Group8 path. It leaves the attention computation and its accumulation order intact.

From the Garage 5060 repository root, prepare a source checkout with

```bash
garage_dir="$(pwd)"
git clone --filter=blob:none https://github.com/iamwavecut/ninfer-all.git ninfer-dev
cd ninfer-dev
git switch --detach bd9571385781e504b8a961b0bccf3f6bf416bc43
git apply "$garage_dir"/engine/ninfer/*.patch
```

To test the decode change independently, start from a second clean checkout at the same revision and apply only `"$garage_dir"/engine/ninfer/decode/*.patch`. To test the combined engine, apply those patches after the sparse prefill patches above. During single-sequence speculative decoding, the modified executor reuses a CUDA Graph for updating QSA and PLE history when the same number of tokens is accepted again. The checked-in patches cover separate experiments so that their effects can be measured individually.

A separate Q4_K experiment specializes two Qwen4 projections on 36-SM Blackwell for verification widths of 2, 4 and 5. The kernel reads the quantization scales together and streams the activation columns to lower register use. Apply `"$garage_dir"/engine/ninfer/q4-verify/*.patch` in a clean checkout to test it independently.

Build with the upstream instructions for SM120. Use the same toolchain and flags in a clean checkout at the pinned revision for the source baseline. Full-model comparisons follow the [Garage 5060 protocol](../../BENCHMARKS.md#ninfer-engine-development). Recommended configurations are listed separately in the [project index](../../README.md).

The patches modify NInfer under its [Apache 2.0 license](LICENSE).

## Reproduce the sparse prefill kernel comparison

Use a clean checkout at `bd9571385781e504b8a961b0bccf3f6bf416bc43`, the CUDA 13.4.3 toolkit, GCC 13 and an RTX 5060 Ti 16 GB. Run from the Garage 5060 repository. The command builds the upstream and patched kernels into the same temporary executable. It checks the three generated source hashes before compiling. Allow the benchmark exclusive access to the GPU. On a multi-GPU system, set `CUDA_VISIBLE_DEVICES` to the 16 GB card before starting.

```sh
python3 engine/ninfer/benchmarks/prefill.py \
  --source /path/to/clean/ninfer-all --cuda /usr/local/cuda --cxx g++-13
```

Both implementations use the paged BF16 Group-8 dispatch. The fixture times 128, 1,024 and 2,048 query tokens. It alternates which kernel runs first across 20 pairs per width and reports the median of the individual stock/candidate time ratios. It also checks partial tiles and KV page boundaries, compares every output element in BF16 and checks selected queries against an FP64 reference. Compilation products and individual timings are temporary. To measure latency for a full model request, use the [single-user engine protocol](../../BENCHMARKS.md#ninfer-engine-development).
