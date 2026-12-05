# RTX 5060 Ti 16 GB test plan

1. **Qwen4 feasibility.** Verify both artifact hashes and the runtime digest. Start with one request, 8K context, device experts, NVMe-backed n-gram table and drafting off. Record actual placement, memory use, arithmetic answer, Italian prose and a Python function checked against fixed examples.
2. **Qwen4 profile selection.** Compare plain decoding and MTP on identical prompts, sampling and output budgets. Start with short prompts, then fresh 2K and 6K prompts within the 8K window. Measure cold loading separately, then time to first visible token, prompt throughput, generation throughput, total request time and peak VRAM. Use repetitions and answer checks transiently during selection. Measure a repeated prefix separately. Record page-cache conditions and RAM/swap pressure.
3. **Qwen4 engine comparison.** Pin a Qwen4-compatible llama.cpp build and the matching source GGUF and PLE table. Record conversion differences, KV precision, template, tokenizer and actual CPU/GPU placement. Compare both engines with drafting off before comparing tuned profiles. Run one engine at a time, alternate order and report median and range from at least three measured repetitions per case.
4. **Qwen3.8-27B control.** Reuse the earlier UD-IQ4_XS llama.cpp profiles at 64K and 128K. Repeat short generation, long-context retrieval and identical-prefix reuse. Report configured context separately from occupied context. Use the same short chat workload as Qwen4 to compare end-user experience across models.
5. **Inkling 2 Mini replication.** Record available host memory before loading experts. Compare NInfer and llama.cpp with 2048- and 10000-token prompts and 128-token generation. Match the published fit settings and record placement, PCIe traffic where observable and memory pressure. Test DSpark separately after the plain-decoding baseline. [Upstream protocol](https://github.com/iamwavecut/ninfer-all/blob/ded1dba30380549646a3c303f0ede55a94209301/docs/inkling2.md#experts-in-host-memory)

## Long-context selection

Compare one active user at approximately 8K, 32K, 64K and 128K input tokens, with 128 generated tokens per request. Cross Qwen4 UD-IQ1_S and UD-IQ4_XS, and Inkling 2 Mini UD-IQ4_XS and UD-Q2_K_XL, with each runtime's 16-bit and 8-bit KV formats. The native formats differ across engines. Run one engine at a time on NVMe with drafting off, independent synthetic prompts, and no prefix reuse. Generate three prompts per context and reuse their exact text for every candidate of that model.

Compare **prefill tokens/s** and **committed decode tokens/s** independently. Single-user runs use fresh input, zero prefix reuse and a fixed output budget. Exclude candidates that miss the requested context, truncate the output or fail to recover the marker in any of the three requests. Draft proposals count only after verification. The throughput metrics exclude model loading.

Within each model, weight quantization, input length and output budget, select the fastest prefill profile, fastest decode profile and a balanced profile. The balanced profile maximizes the lower of its prefill rate divided by the best prefill rate and its decode rate divided by the best decode rate. Publish one configuration when the same setup wins multiple objectives. Retain the winning recipes; candidate timings and responses are transient.

For an independent check against a local server with sufficient context capacity, run:

```bash
python3 scripts/bench_fresh_tokens.py --port 18087 --context 32768 --output-tokens 128
```

This second workload uses a different deterministic ledger and marker locations. It prints both rates for three requests as medians and the hashes of the prompts. Compare runs with the same prompt hashes and output budget. A winner describes this machine and the eligible configurations tested.
