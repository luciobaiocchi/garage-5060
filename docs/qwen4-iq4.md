# Qwen4-35B-A3B at four bits on the RTX 5060 Ti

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

In a second terminal, run `python3 scripts/bench_qwen4_iq4.py`. The client sends six independent raw coding prompts, disables prompt-cache reuse and uses greedy decoding. Each response has a fixed token budget, even if the model emits an end-of-sequence token. The first is a warm-up. The final three exercise longer generation. The client prints native decode throughput and checks the token counts. These timings do not score code execution or patch correctness.
