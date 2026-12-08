# Roadmap

Garage 5060 targets one user running local AI on one RTX 5060 Ti with 16 GB of VRAM. Each recommended workflow should include a pinned configuration, an example input, a way to check the output, and a repeatable command.

Start with the Qwen coding baseline. The next independent runs cover streaming speech recognition and image generation/editing with FLUX.2 klein 4B. Measure host RAM and swap as well as VRAM before trying a larger challenger. The [December 2026 market review and model shortlist](docs/model-shortlist.md) gives the evidence, alternatives, licenses and acceptance measures for each workflow.

The long-term audio and image goal is a replayable local assistant that listens, answers and speaks on one 16 GB card, alongside an image recipe with inspectable outputs, fixed prompts and a bounded host-memory footprint. The first milestone covers complete recordings and still images.

## Verified today

Qwen4-35B-A3B on NInfer and Inkling 2 Mini on llama.cpp each recovered a reference in two fresh 32K chats with 128 generated tokens. Offline English transcription and synthesis have also been replayed with Qwen resident at 8K across all four speech-model pairs. [Voice recipes and results](docs/speech.md) [Profiles and measurements](README.md#verified-single-user-profiles-at-32k)

## First release — local coding and debugging

1. **Establish the baseline.** Run Qwen through Aider on roughly ten English-language issues, including multi-file fixes. Pin each repository revision and acceptance test. Set the same time and retry budgets for each configuration. Reserve some issues before tuning.
2. **Ship the first opt-in tool pack.** The debugging pack reads the selected checkout, reproduces a failure, edits a disposable worktree, and runs the project's tests. Start with one reproducible issue. The first release passes when a second 5060 Ti owner can replay it with one command and produce a patch that passes the original acceptance tests without manual edits.
3. **Tune against outcomes.** Change one harness decision at a time, starting with file selection or the test output shown on retries. Score held-out issues by fixes within budget, manual interventions, and elapsed time to a passing patch. For issues both configurations solve, compare time directly. Compare Qwen quantizations with the harness fixed, then run Inkling on the same suite.

## Media workflows

| Workflow | Candidates to test | First replay and acceptance measure |
| --- | --- | --- |
| Speech to text | Whisper and Parakeet verified for files. Nemotron 3.5 ASR Streaming 0.6B next | Measure partial transcript delay and accuracy on live English audio. |
| Image generation and editing | FLUX.2 [klein] 4B and Qwen-Image-2.1 | Generate from a fixed prompt and edit one region. Blind-rate the requested change and preservation of surrounding details. Record time, peak VRAM and swap. |
| Vision and document reading | PaddleOCR-VL-1.8 for tables and Qwen3-VL-4B-Instruct for screenshots | Check the recovered table cells against a scanned page and verify a screenshot-assisted bug fix with a test. |
| Speech synthesis and voice | Kokoro-82M and Pocket TTS verified for WAV output | Connect microphone, assistant and synthesis. Check intelligibility and time from end of speech to first audible reply. |
| Video generation | Wan2.2-TI2V-5B and LTX-Video 2B 0.9.8 distilled | Animate the same source image at a common frame rate and resolution. Assess motion and consistency across frames, time per clip, RAM, VRAM and swap. |

## Additional opt-in tool packs

Each pack gets access only to the folders and actions the user selects. Publish a small replay fixture and a check for each pack before recommending it.

- **Photo library.** Compare SigLIP 2 Base/16-224 and Qwen3-VL-Embedding-2B. Give the agent read-only access to the selected photos and a separate writable catalog. Let it read capture dates, inspect images, suggest scene and event tags, and create virtual albums such as “family birthdays outdoors.” People searches use labels the owner supplied or confirmed. Test with a labeled sample, count incorrect inclusions and missed matches, and verify that the source paths, metadata, and file hashes are unchanged after two runs.
- **Document search.** Compare Qwen3-Embedding-0.6B alone and with Qwen3-Reranker-0.6B. Index selected local documents and answer with file and page or section citations. On a small reference collection, check that each citation supports the answer and that an unsupported question returns no match.
- **Personal assistant.** Compare Gemma 4 E4B IT and the existing Qwen4 profile on the same permitted tool calls. Turn selected notes into a draft agenda or follow-up. The initial pack can read the selected notes and write drafts to an output folder. Sending a message or changing a calendar requires a separate user action.

## Additional categories to explore

- **Meeting diarization.** Compare pyannote Community-1 and Streaming Sortformer on a recording with overlapping speech and known speaker turns.
- **Music stem separation.** Compare HT Demucs and its fine-tuned variant against a recording with known stems.
- **Protein models.** Track ESM3 and ProtGPT2 as published examples of protein generation. The first local science benchmark compares ESM-2 8M and 35M on retrieval of known, reviewed plant proteins. [Papers, model cards and evaluation plan](docs/model-shortlist.md#exploratory-workflows)

For promoted configurations, publish the command, model and runtime revisions, relevant hashes, aggregate results, and resource requirements. Record tool and model timings separately when either can explain a workload's latency.
