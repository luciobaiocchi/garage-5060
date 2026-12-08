# RTX 5060 Ti 16 GB test plan

1. **Qwen4 feasibility.** Verify both artifact hashes and the runtime digest. Start with one request, 8K context, device experts, NVMe-backed n-gram table and drafting off. Record actual placement, memory use, arithmetic answer, Italian prose and a Python function checked against fixed examples.
2. **Qwen4 profile selection.** Compare plain decoding and MTP on identical prompts, sampling and output budgets. Start with short prompts, then fresh 2K and 6K prompts within the 8K window. Measure cold loading separately, then time to first visible token, prompt throughput, generation throughput, total request time and peak VRAM. Use repetitions and answer checks transiently during selection. Measure a repeated prefix separately. Record page-cache conditions and RAM/swap pressure.
3. **Qwen4 engine comparison.** Pin a Qwen4-compatible llama.cpp build and the matching source GGUF and PLE table. Record conversion differences, KV precision, template, tokenizer and actual CPU/GPU placement. Compare both engines with drafting off before comparing tuned profiles. Run one engine at a time, alternate order and report median and range from at least three measured repetitions per case.
4. **Qwen3.8-27B control.** Reuse the earlier UD-IQ4_XS llama.cpp profiles at 64K and 128K. Repeat short generation, long-context retrieval and identical-prefix reuse. Report configured context separately from occupied context. Use the same short chat workload as Qwen4 to compare end-user experience across models.
5. **Inkling 2 Mini replication.** Record available host memory before loading experts. Compare NInfer and llama.cpp with 2048- and 10000-token prompts and 128-token generation. Match the published fit settings and record placement, PCIe traffic where observable and memory pressure. Test DSpark separately after the plain-decoding baseline. [Upstream protocol](https://github.com/iamwavecut/ninfer-all/blob/ded1dba30380549646a3c303f0ede55a94209301/docs/inkling2.md#experts-in-host-memory)

## NInfer engine development

Garage 5060 develops a single-user NInfer fork for the RTX 5060 Ti 16 GB. The target is higher fresh-prompt prefill throughput and higher committed generation throughput than the fastest compatible upstream NInfer setup on this card. Profile the running model, change the runtime or CUDA kernels that dominate each phase, and measure each change through the server.

Compare the upstream release binary, an unmodified source build from its exact revision, and the patched build. Match build options for the two source builds. Use the same weights, tokenizer, drafter, prompt token IDs, output budget, sampling, placement and device power profile. Include upstream DFlash2 and its adaptive mode where supported. Alternate process order, repeat fresh requests and verify greedy output token IDs and retrieval quality. Report both phases for each workload. A kernel microbenchmark can motivate an experiment. A reproducible full-model result against the best upstream arm earns a recommendation. A claim about other engines additionally requires comparable measurements against them.

For a phase gain below 3% that appears in both initial run orders, repeat the comparison in eight independent process orders. Run the clean build twice in each order to estimate the variation between identical binaries. Qualify the smaller gain when all eight paired order medians favor the fork, their median exceeds the 75th percentile of that same-binary variation, and the other phase stays within the 2% regression allowance. The unit of repetition is the process order. Prompt pairs within an order share the same process.

The source-paired study uses release `2026-12-06.2` at `bd9571385781`. A fork that qualifies there also has to beat the official `2026-12-06.3` package at `45fa9d8d5d58` before publication. For each workload, screen the available upstream configurations on the newer package, then test the fork against its matching launch and the two fastest qualifying screen settings for that phase. Run both process orders on held-out documents with identical final token IDs. Use eight new orders and a same-package noise estimate for small gains. Each winning objective records the official package, server and loaded CUDA backend hashes, along with both rates. [Upstream source comparison](https://github.com/iamwavecut/ninfer-all/compare/bd9571385781e504b8a961b0bccf3f6bf416bc43...45fa9d8d5d587267a6b3b4c22ece3ef8d1c8e9fa)

## Basalt 0.7.0 standard Qwen4 benchmark

Use the Linux x64 release at `bf55f01d0f` and the official NVFP4 pack at model revision `6c7102b35b5ab96076652f771ad25fb6df8d5062`. From the extracted release directory, run the three standard decode fixtures and one fresh prefill on a single GPU. Run each seed in a fresh process. [Basalt release](https://github.com/jesdga95/basalt/releases/tag/v0.7.0) · [Pinned model](https://huggingface.co/jesdga/Qwen4-35B-A3B-Basalt/tree/6c7102b35b5ab96076652f771ad25fb6df8d5062)

```sh
for seed in 6173 6174; do
  bin/basalt-bench --model "$PACK" --gpu 0 --seed "$seed" --no-windows \
    -t conv,struct,prose -p 16384 -o json -- --kv int8 --prompt-cache 0 --drafter dflash2
done
```

The released fixtures have 38 conversation, 98 structured and 19 prose input tokens. Their output limits are 1,200, 8,192 and 1,200 respectively. The benchmark labels the prefill `pp16384`. Its Qwen4 fixture sends 16,676 actual input tokens and requests up to 32 output tokens. The NInfer replay uses the same IDs, order, sampling parameters, natural stopping rules and output limits. Record how many tokens each system actually emits. Keep the pack identity and each engine’s timing convention with the result. [Upstream benchmark source](https://github.com/jesdga95/basalt/blob/bf55f01d0fcaa512f683524e24eaae744f4209d8/src/program/bench_main.cpp)

The Basalt author reported up to 334 tok/s for structured output and 172 tok/s for conversation on a 5060 Ti. A second user reported 7,057 tok/s at `pp16384` and 398, 172 and 152 tok/s for structured, conversation and prose on a 5060 Ti 16 GB with 128 GB of quad-channel DDR4-3200. The local comparison records this workstation’s own observations separately. [Author’s report](https://www.reddit.com/r/LocalLLaMA/comments/1ydxtgx/basalt_070_qwen435ba3b_up_to_1099_toks_struct/) · [Community hardware and results](https://www.reddit.com/r/LocalLLaMA/comments/1ydxtgx/comment/19tp3f88nfw3m/)

## Published Qwen4 context lengths

| Project | Hardware | What the benchmark measures |
| --- | --- | --- |
| [NInfer RTX 4090 fork](https://github.com/spk-c/ninfer-all-rtx4090#locked-vs-unlocked-gpu--prefill-tokenss) | RTX 4090 | Prompt and decode throughput at 16K, 64K, 128K and 200–204K input. The project identifies changes in prompt, chunk size and runtime across columns. |
| [NInfer upstream](https://github.com/iamwavecut/ninfer-all/blob/master/docs/qwen4-35b-a3b.md) | RTX 3090, 4090 and 5090 | Qwen4 sweeps reach 1,048,098 actual prompt tokens, with expert placement and drafting identified per run. |
| [Aktor Lab’s Basalt measurements](https://github.com/aktor-lab/Qwen4-Basalt-NVFP4/blob/main/receipts/rtx5060ti-16gb-interactive-20261204/RESULTS.md) | One RTX 5060 Ti 16 GB | 8,192, 32,768 and 131,072 input tokens. At 131,072 the coding task generated 400 tokens at 103.12 tok/s with MTP and 64.50 tok/s without drafting. |
| [llama.cpp CUDA PR 33682](https://github.com/ggml-org/llama.cpp/pull/33682) | One RTX 5060 Ti 16 GB | Q4_K_M decode measured over 128 output tokens with 0, 16K, 32K and 64K tokens prefilled. The 128K figure in the same report measures memory allocation. |

Garage uses a single-user reference-retrieval task. Weight precision, memory placement, prompt content, output length and speculative acceptance all affect comparisons across these reports.

## Resource use and latency by phase

On Linux the public benchmark clients observe the local server and write one aggregate JSON per execution to volatile storage. Pass `--server-pid` if the server PID is hidden from the listener lookup. The sampler reads the NVIDIA driver through NVML and Linux process counters through procfs. It starts at 200 ms after a phase change, uses 0.5–2 s during stable active work and 6 s during stable idle periods. It briefly increases the sampling frequency near the first-token time observed on preceding requests. Phase attribution uses the actual events and timings.

| Metric | Interpretation |
| --- | --- |
| GPU utilization and memory activity | Driver-reported percentages at each observation. The driver averages activity over its own reporting interval. |
| VRAM and RAM | Sampled allocation on the whole GPU, VRAM allocated to the server's process tree, process-tree RSS, system RAM in use (`MemTotal - MemAvailable`), available RAM and swap use, in MiB. RSS includes resident file-backed pages. |
| CPU utilization | System-wide non-idle percentage and process-tree CPU percentage. One fully occupied core contributes 100% to the latter. |
| Clock, power and temperature | Observed SM and memory clocks in MHz, board power in watts and GPU temperature in degrees Celsius. |
| Request latency | Client wall time, observed time to the first content/token event in a stream, engine prefill and generation times, and mean generation interval in milliseconds. Delivery gaps are collected separately for chunks and for consecutive events that each carry a single identified token. |

For a streamed request the first generated event marks the transition into generation. For a buffered API with verified sequential native timings, the sampler assigns resource observations only when their entire sampling interval fits inside a provable phase window. Transport overhead and samples across an uncertain boundary stay in the combined request bucket. Other buffered APIs retain combined resources with their native timing fields. Missing observations remain distinguishable from measured zeros.

Statistics include a time-weighted mean and sampled extrema. The streaming client accumulates delivery histograms in memory. Median bounds appear after three observations and p95 bounds after twenty. Each active buffered request has at most 256 time buckets. Per-request-label summaries are capped at sixteen distinct labels per execution. The benchmark stores phase aggregates and a measurement identity for the run. The public campaign associates a winning profile with its measured requests by that identity.

In a published profile, `origin: winning_execution` identifies the scored requests, and `origin: separate_replay` identifies a later run of the same workload and configuration with the original throughput ranking retained. The `availability` field reads `partial` when only some winning execution records are available and `not_recorded` when none are available, while `server_lifetime` reports the collector's full observation interval, which can include startup, unscored work and teardown.

For example, with the local server running, reproduce a retrieval benchmark and inspect the aggregate returned for that run. Use the instance ID printed in `phase_metric_ref`.

```bash
python3 scripts/bench_fresh_tokens.py --port 18087 --context 32768 --workload heldout
python3 scripts/phase_metrics.py show --case fresh-heldout-32768-128 --instance INSTANCE_ID
```

For the pinned NInfer Qwen4 and llama.cpp builds with sequential native phase clocks, add `--native-serial` to the fresh-token command. To select a different receipt directory pass `--telemetry-dir DIR` to the benchmark and `--ram DIR` to the viewer.

## Long-context selection

The reference workstation uses one GeForce RTX 5060 Ti 16 GB at a 180 W power limit, a Ryzen 5 3600 (6 cores, 12 threads), 16 GB of system RAM (15.54 GiB visible to Linux) and NVMe storage for active weights. Under inference load the GPU negotiates PCIe 3.0 ×8. The campaign runs on Linux Mint 22.3, kernel `7.0.0-38-generic`, NVIDIA driver `595.99.02`. Host memory, CPU and the PCIe link affect configurations that move experts between RAM and VRAM.

Compare one active user at approximately 8K, 32K, 64K and 128K input tokens, with 128 generated tokens per request. Cross Qwen4 UD-IQ1_S and UD-IQ4_XS, and Inkling 2 Mini UD-IQ4_XS and UD-Q2_K_XL, with each runtime's 16-bit and 8-bit KV formats. The native formats differ across engines. Run one engine at a time on NVMe with drafting off, independent synthetic prompts, and no prefix reuse. Generate three prompts per context and reuse their exact text for every candidate of that model.

Compare **prefill tokens/s** and **committed decode tokens/s** independently. Single-user runs use fresh input, zero prefix reuse and a fixed output budget. Exclude candidates that miss the requested context, truncate the output or fail to recover the marker in any of the three requests. Draft proposals count only after verification. The throughput metrics exclude model loading.

Within each model, weight quantization, input length and output budget, select the fastest prefill profile, fastest decode profile and a balanced profile. The balanced profile maximizes the lower of its prefill rate divided by the best prefill rate and its decode rate divided by the best decode rate. Publish one configuration when the same setup wins multiple objectives. Retain the winning recipes; candidate timings and responses are transient.

With the winning server running, reproduce the primary ledger text or the independent audit workload using the same input and output budgets as the recipe. A recipe with `"workload": "heldout-audit"` uses the `heldout` option.

```bash
python3 scripts/bench_fresh_tokens.py --port 18087 --workload ledger --context 32768 --output-tokens 128
python3 scripts/bench_fresh_tokens.py --port 18087 --workload heldout --context 32768 --output-tokens 128
```

The client sends fresh token IDs to the server's native completion endpoint. It checks marker recovery, the uncached input count and the full output budget, then prints the median prefill and decode rates across three requests. It uses the campaign seeds automatically. The audit workload places its marker at a different location in each document.

To compare engines, repeat the same command against the second server with `--row-counts R0 R1 R2`, substituting the three integers printed by the first run. This fixes the texts even when the servers choose slightly different lengths during tokenization. For the primary ledger, compare the three prompt hashes. For the independent audit, each request must also have the same processed prompt count and token-ID hash on both engines. The client prints all three values for each prompt. A winner describes this machine and the eligible configurations tested. A quantization labeled `sole_valid_configuration` had one usable launch after the other tested alternatives failed quality checks or exceeded available memory. All three objectives replay the same setup. There is no measured speedup for that selection.

### Italian writing and Python generation

The `mixed` workload uses three 8K prompts and exactly 512 generated tokens per prompt. The Italian tasks ask for a ticketing note and a seminar announcement. Each answer must include two correctly calculated facts. The Python task checks the syntax of a function and its literal result for a supplied example. The checker parses generated code without executing it. These checks cover the specified facts and example only.

```sh
python3 scripts/bench_fresh_tokens.py --workload mixed --context 8192 --output-tokens 512
```

When comparing plain and speculative decoding, use the same reported `--row-counts` and verify that both the text hashes and token-ID hashes match. The mixed recipe ranks the median throughput across these three tasks.

### Chat-template retrieval

The `chat-audit` workload puts the independent audit document in one user message and asks the running server to render its chat template with thinking disabled. The client sends the resulting token IDs with prefix reuse disabled and checks the reference in each answer. The input budget includes the template. The campaign screens 8K and 32K, then tests 64K and 128K for model and weight combinations that passed at 32K. To compare engines, reuse all three row counts and check the rendered prompt and token-ID hashes.

Inkling 2's native template uses `reasoning_effort` to print the thinking level in the system message. NInfer maps disabled thinking to level zero. On the pinned llama.cpp build, the equivalent server option is `--chat-template-kwargs '{"reasoning_effort":"none"}'`. A recipe that needs it includes the option in its launch arguments. The same client command works for both engines.

```bash
python3 scripts/bench_fresh_tokens.py --workload chat-audit --context 32768 --output-tokens 128
```
