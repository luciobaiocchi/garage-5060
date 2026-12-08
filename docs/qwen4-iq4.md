# Qwen4-35B-A3B at four bits on the RTX 5060 Ti

## Short coding prompts

On the isolated workstation, three independent 16–20-token prompts generated 512 tokens each at **57.8, 60.0 and 62.5 tok/s**. Median decode was **60.0 tok/s**. We first sent three 128-token requests to warm up the model. During the three longer outputs, total device memory peaked at 15.53 GiB and GPU power averaged 90 W. A run during a simultaneous model download and conversion reached 47.8 tok/s median.

A separate smoke test asked four Python output-tracing questions. With a 400-token allowance, the model identified the expected numeric values in its explanations. None of the four replies could be parsed directly as the requested JSON array. Forcing an integer-array JSON schema produced four parseable replies and zero correct arrays. A calling application should validate the actual values. These four items do not establish relative coding quality across quantizations.

## Reproduce the coding completions

The workstation has a Ryzen 5 3600, 16 GB of system RAM and a 16 GB RTX 5060 Ti. The two UD-IQ4_XS GGUF shards total 29.84 GiB on disk. Keep both in the same directory. llama.cpp fits tensors across GPU and host memory, with memory-mapped weights on the SATA SSD. The server below reserves an 8,192-token context for one user.

Use the Linux x64 CUDA 12 build from the [pinned runtime release](https://github.com/unslothai/llama.cpp/releases/tag/b12966-mix-e49c75f). Its archive checksum and extraction instructions are in the [runtime recipe](../configs/recommended/inkling-32768-native-chat-audit.json).

```bash
mkdir -p models/iq4
hf download unsloth/Qwen4-35B-A3B-GGUF \
    --revision 85a51187d937d87d799be9a10fa30732ee31432c \
    --include 'UD-IQ4_XS/*.gguf' --local-dir models/iq4
(cd models/iq4/UD-IQ4_XS && sha256sum -c <<'SUMS'
513d029c8c267ee07c9d6742dd9958629bb73d4046604524ce3a6734b813120c  Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf
419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4  Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf
SUMS
)

runtime=./models/llama-runtime
LD_LIBRARY_PATH="$runtime:${LD_LIBRARY_PATH:-}" "$runtime/llama-server" \
    -m models/iq4/UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf \
    -c 8192 --fit-ctx 8192 --fit-target 384 --no-context-shift -np 1 \
    -fa on -ctk q8_0 -ctv q8_0 -b 512 -ub 256 -t 6 -tb 6 \
    --host 127.0.0.1 --port 18636
```

This build needs the CUDA 12 runtime and cuBLAS libraries. If they live outside the system loader path, include their directory in `LD_LIBRARY_PATH`. Before benchmarking, run `"$runtime/llama-server" --list-devices` in that environment and check that it lists the RTX 5060 Ti.

In a second terminal, run `python3 scripts/bench_qwen4_iq4.py`. The client sends six independent raw coding prompts, disables prompt-cache reuse and uses greedy decoding. Each response has a fixed token budget, even if the model emits an end-of-sequence token. The first is a warm-up. The final three exercise longer generation. The client prints native decode throughput and checks the token counts. These timings do not score code execution or patch correctness.

## The same 32K documents at IQ1 and IQ4

For IQ4, set both `-c` and `--fit-ctx` to `33024` in the launch above and run `python3 scripts/bench_qwen4_iq4.py --audit-32k`. The client checks the input token IDs against the published IQ1 digests, requires zero reused tokens and checks each retrieved audit reference. The two inputs contain 32,752 and 32,761 tokens. Both profiles recovered both markers and generated 128 tokens per request.

| Profile | Median prefill | Median prompt time | Median decode |
| --- | ---: | ---: | ---: |
| IQ4_XS · llama.cpp · Q8_0 KV | 480 tok/s | 68.32 s | 47.7 tok/s |
| IQ1_S · NInfer · DFlash2 · BF16 KV | 4,075 tok/s | 8.04 s | 188.7 tok/s |

The IQ4 run used one server launch. Sampling observed 15.18 GiB of total device memory in use during both phases. GPU utilization averaged 92% during prefill and 66% during decode. A file checksum check shared the SATA drive during part of the run. The two profiles use different engines, weight precision and memory placement, so this measures the complete configurations. [IQ4 recipe and phase measurements](../configs/recommended/qwen4-iq4-32768-chat-audit.json) · [IQ1 benchmark](../engine/ninfer/qwen4-32k.md)

## Replay the 128K comparison

Set both `-c` and `--fit-ctx` to `131328` in the CUDA launch above. This reserves room for the reply. With the server running, use `python3 scripts/bench_qwen4_iq4.py --audit-128k`. The client checks the input IDs against the NInfer 128K recipe and asks for 128 fresh output tokens from each document.

On one warm server, both 131,061- and 131,056-token inputs matched the IQ1 inputs and returned the correct reference. Median throughput was **381.0 tok/s** for prefill and **28.6 tok/s** for generation. The median native prompt phase took **344.1 s**. Total GPU memory peaked at **15.67 GiB** across sampled prefill and decode intervals. These rates use the pinned `b12966-mix-e49c75f` CUDA 12 build with Q8_0 KV and host offload. [Four-bit recipe and phase measurements](../configs/recommended/qwen4-iq4-131072-chat-audit.json) · [IQ1 results on the same documents](../engine/ninfer/qwen4-32k.md#replay-at-128k)
