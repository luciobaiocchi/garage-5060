# Roadmap

Garage 5060 targets one user running local AI on one RTX 5060 Ti with 16 GB of VRAM. Each recommended workflow should include a pinned configuration, an example input, a way to check the output, and a repeatable command.

## Verified today

Qwen4-35B-A3B on NInfer and Inkling 2 Mini on llama.cpp each recovered a reference in two fresh 32K chats with 128 generated tokens. These runs establish inference baselines. Coding, media, and assistant workflows below are planned. [Profiles and measurements](README.md#verified-single-user-profiles-at-32k)

## First release — local coding and debugging

1. **Establish the baseline.** Run Qwen through Aider on roughly ten English-language issues, including multi-file fixes. Pin each repository revision and acceptance test. Set the same time and retry budgets for each configuration. Reserve some issues before tuning.
2. **Ship the first opt-in tool pack.** The debugging pack reads the selected checkout, reproduces a failure, edits a disposable worktree, and runs the project's tests. Start with one reproducible issue. The first release passes when a second 5060 Ti owner can replay it with one command and produce a patch that passes the original acceptance tests without manual edits.
3. **Tune against outcomes.** Change one harness decision at a time, starting with file selection or the test output shown on retries. Score held-out issues by fixes within budget, manual interventions, and elapsed time to a passing patch. For issues both configurations solve, compare time directly. Compare Qwen quantizations with the harness fixed, then run Inkling on the same suite.

## Media workflows

| Workflow | First replay and acceptance measure |
| --- | --- |
| Speech to text | Transcribe an English recording with a reference transcript. Report word error rate and processing time per minute of audio. |
| Image generation and editing | Generate an image from a fixed prompt and edit one specified region. Publish a blinded assessment of the requested change and preservation of surrounding details, plus time and peak VRAM. |
| Vision and document reading | Extract a table from a scanned page and interpret a bug screenshot. Check recovered cells against the source and verify the screenshot-assisted fix with a test. |
| Speech synthesis and voice | Read an English response aloud, then connect microphone, model, and speech synthesis for one local conversation. Check intelligibility and time from end of speech to first audible reply. |
| Video generation | Animate a supplied image for a fixed duration, resolution, and frame rate. Assess the requested motion and consistency across frames and report elapsed time, RAM, and VRAM. |

## Additional opt-in tool packs

Each pack gets access only to the folders and actions the user selects. Publish a small replay fixture and a check for each pack before recommending it.

- **Photo library.** Give the agent read-only access to the selected photos and a separate writable catalog. Let it read capture dates, inspect images, suggest scene and event tags, and create virtual albums such as “family birthdays outdoors.” People searches use labels the owner supplied or confirmed. Test with a labeled sample, count incorrect inclusions and missed matches, and verify that the source paths, metadata, and file hashes are unchanged after two runs.
- **Document search.** Index selected local documents and answer with file and page or section citations. On a small reference collection, check that each citation supports the answer and that an unsupported question returns no match.
- **Personal assistant.** Turn selected notes into a draft agenda or follow-up. The initial pack can read the selected notes and write drafts to an output folder. Sending a message or changing a calendar requires a separate user action.

For promoted configurations, publish the command, model and runtime revisions, relevant hashes, aggregate results, and resource requirements. Record tool and model timings separately when either can explain a workload's latency.
