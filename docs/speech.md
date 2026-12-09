# English speech on Garage 5060

Transcribe a local WAV or FLAC recording, or turn a line of English text into a 24 kHz mono WAV. Both commands work offline after setup. The benchmark host has one RTX 5060 Ti 16 GB, a six-core Ryzen 5 3600, 16 GB of RAM and SATA storage for the weights.

## Which profile to use

Whisper was fastest for transcribing files. Parakeet made fewer word errors on this English sample and leaves the GPU available for chat. For the assistant voice, start with Pocket TTS. Its four synthesized sentences round-tripped exactly with the test recognizer. Kokoro generated the WAVs faster and used less RAM.

| Task and profile | Device and settings | Speed (× real time) | Median request | Word check | Peak process RAM / VRAM |
| --- | --- | ---: | ---: | --- | ---: |
| STT · Whisper large-v3-turbo | RTX 5060 Ti, CTranslate2 FP16, greedy, English | 48.6× | 0.187 s | 29 / 943 errors, 3.08% WER | 831 / 2,284 MiB |
| STT · Parakeet TDT 0.6B v3 | Ryzen 5 3600, ONNX Runtime INT8, 6 threads | 25.3× | 0.331 s | 18 / 943 errors, 1.91% WER | 1,545 / 0 MiB |
| TTS · Pocket TTS | Ryzen 5 3600, PyTorch FP32, 6 threads, Alba | 2.97× | 0.989 s | 0 / 37 round-trip word errors | 936 / 0 MiB |
| TTS · Kokoro-82M | Ryzen 5 3600, ONNX Runtime FP32, 6 threads, af_sarah | 3.57× | 0.799 s | 3 / 37 round-trip word errors | 543 / 0 MiB |

Single-user replay on 8 December 2026. Each transcription run processed 361.955 seconds of audio. The memory figures are sampled maxima during warm requests. Peak total GPU memory for Whisper, including the desktop, was 2,829 MiB. The CPU runs measured zero process VRAM. All four runs recorded zero swap use.

## Listen to the same story

Both CPU voices read the same [94-word English story](assets/speech/listening.txt). Listen for the pause before the question about the race and the timing of Nora’s final line. [Listen on the site](https://luciobaiocchi.github.io/garage-5060/speech.html#voice)

| Voice | Finished recording | Time to synthesize | Listen |
| --- | ---: | ---: | --- |
| Kokoro · Sarah | 28.71 s | 9.98 s | [Kokoro WAV](assets/speech/kokoro-story.wav) |
| Pocket TTS · Alba | 26.56 s | 11.38 s | [Pocket WAV](assets/speech/pocket-story.wav) |

Each duration is one warm request on the Ryzen 5 3600, with a CPU build running in the background. Whisper FP16 and Parakeet INT8 independently recovered all 94 words from both recordings, ignoring punctuation and case. This checks intelligibility. You can compare the delivery by ear.

## Run a file through both models

From the repository root on Linux with Python 3.12 and curl, create a virtual environment. For a CPU voice pipeline with the GPU available for a language model, install Parakeet TDT 0.6B v3 and Pocket TTS. The latter uses Kyutai's public English checkpoint and the included Alba voice embedding.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0
python -m pip install 'onnx-asr==0.12.0' 'onnxruntime==1.32.0' 'pocket-tts==4.0.1' \
    'soundfile==0.14.0' 'scipy==1.18.1' 'PyYAML==6.0.4'
python scripts/fetch_speech.py parakeet
python scripts/fetch_speech.py pocket
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1
python scripts/speech.py tts --engine pocket 'Please send the updated file to the team.' reply.wav
python scripts/speech.py stt --engine parakeet reply.wav
```

The measured workstation returned “Please send the updated file to the team.” To store weights on a different drive, pass the same `--assets /path/to/weights` before the engine name when fetching and before `tts` or `stt` when running. The fetcher verifies each file against the [artifact catalog](../configs/speech/artifacts.json).

## Use the GPU for transcription or Kokoro for synthesis

To run Whisper in the same environment, install the CUDA 12 user-space libraries alongside faster-whisper. The test used NVIDIA driver 595.99.02.

```bash
python -m pip install 'faster-whisper==1.2.1' 'ctranslate2==4.9.0' \
    'nvidia-cublas-cu12==12.9.3.13' 'nvidia-cudnn-cu12==9.29.0.40'
libs="$(python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')/nvidia"
export LD_LIBRARY_PATH="$libs/cudnn/lib:$libs/cublas/lib:$libs/cuda_nvrtc/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
python scripts/fetch_speech.py whisper
python scripts/speech.py stt --engine whisper reply.wav
```

For Kokoro, use the same CPU ONNX runtime installed above.

```bash
python -m pip install 'kokoro-onnx==0.6.1'
python scripts/fetch_speech.py kokoro
python scripts/speech.py tts --engine kokoro 'The microphone is ready.' kokoro.wav
```

## Replay the measurements

For transcription, use the public LibriSpeech test-clean split. The replay takes the first line of the lexicographically first chapter transcript for each of the 40 speakers. All engines receive the same mono 16 kHz audio. A process loads one model, warms up once, then handles one file at a time. Request time includes reading and decoding the recording. Word error rate sums edit distances across clips divided by total reference words. Scoring ignores case and punctuation and retains digits.

```bash
mkdir -p runs/speech
curl -fL --retry 3 https://www.openslr.org/resources/12/test-clean.tar.gz -o runs/speech/test-clean.tar.gz
echo '32fa31d27d2e1cad72775fee3f4849a9  runs/speech/test-clean.tar.gz' | md5sum -c
tar -xzf runs/speech/test-clean.tar.gz -C runs/speech
python scripts/bench_speech.py --assets models/speech --engine parakeet --clips runs/speech/LibriSpeech/test-clean
python scripts/bench_speech.py --assets models/speech --engine pocket --wav-dir runs/speech/wav
python scripts/bench_speech.py --assets models/speech --engine pocket --wav-dir runs/speech/wav --roundtrip
python scripts/phase_metrics.py show --case speech-pocket
```

Synthesis uses four fixed sentences totaling 37 reference words after one warm-up. Speed is total audio duration divided by total request time. TTS latency covers the complete waveform in memory and excludes writing the WAV. The round-trip command uses Parakeet to transcribe each synthesized file. Formatting such as “930” versus “nine thirty” incurs word errors. This check covers recognition of the scripted words. Naturalness, long-form audio, noisy microphones, streaming delay and simultaneous LLM load need separate tests.

[LibriSpeech dataset](https://www.openslr.org/12) · [Parakeet](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) · [Whisper](https://huggingface.co/openai/whisper-large-v3-turbo) · [Pocket TTS](https://huggingface.co/kyutai/pocket-tts-without-voice-cloning) · [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M)

## Try the four voice pairs with Qwen

The short question used for the tandem test is available in both voices. [Kokoro question](assets/speech/kokoro.wav) · [Pocket question](assets/speech/pocket.wav)

Garage generated both recordings locally. The Pocket sample uses the stock embedding derived from Alba MacKenna’s Casual voice recording. [Voice source](https://huggingface.co/kyutai/tts-voices#alba-mackenna) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Prepare the Qwen assets and NInfer executable from the [32K build guide](../engine/ninfer/qwen4-32k.md). Start the voice profile in one terminal. It keeps DFlash2, device-resident experts and BF16 KV, and sets an 8,192-token context and a 512-token prefill chunk.

```bash
python scripts/serve_voice_qwen.py --assets ./models --executable ./qwen4-sm120a/ninfer-serve
```

Open a second terminal in the speech environment, with the CPU thread and CUDA library variables from the setup above. Choose either bundled sample or your own English WAV or FLAC file. This command transcribes it, sends the transcript to the local Qwen endpoint and writes the spoken answer. Switch the two flags independently to try every pair.

```bash
python scripts/voice_chat.py --stt whisper --tts pocket docs/assets/speech/kokoro.wav reply.wav
```

| STT → TTS with Qwen resident | STT | LLM round trip | Synthesis and write | Whole turn | Peak card VRAM |
| --- | ---: | ---: | ---: | ---: | ---: |
| Parakeet → Kokoro | 146 ms | 44 ms | 422 ms | 611 ms | 12,581 MiB |
| Parakeet → Pocket | 138 ms | 45 ms | 464 ms | 648 ms | 12,581 MiB |
| Whisper → Kokoro | 163 ms | 43 ms | 428 ms | 638 ms | 14,806 MiB |
| Whisper → Pocket | 161 ms | 43 ms | 506 ms | 710 ms | 14,806 MiB |

Each pair processed the same 2.69-second synthetic question four times and answered “You get pink.” Values are per-column medians of the final three turns. Timing starts with the recording already available and ends when the complete WAV is written. Speech model loading, microphone capture and playback are outside the timer. Qwen reused part of the repeated prompt. Peak VRAM covers the whole GPU during the request. System swap in use ranged up to 1.42 GiB across these trials. This is a short file-based coexistence check. The original 32K profile worked with Parakeet and both voices, but Whisper FP16 failed to allocate enough GPU memory alongside it.

## Keep 32K context with Whisper on the GPU

For long documents and voice, start the **original 32K Qwen server** from the [build and run guide](../engine/ninfer/qwen4-32k.md). Use `--stt whisper-int8` with either voice. CTranslate2 computes with INT8 weights and FP16 activations on CUDA using the same Whisper download. Parakeet remains an alternative on the CPU.

```bash
python scripts/check_voice_context.py --stt whisper-int8
python scripts/voice_chat.py --stt whisper-int8 --tts kokoro docs/assets/speech/kokoro.wav reply.wav
```

With the same Qwen weights, a capacity of 33,024 tokens and BF16 KV, changing only the prefill chunk from 4,096 to 512 reduced NInfer's reported workspace from 3,131 to 1,675 MiB. Both configurations reported 757 MiB of model state. This smaller chunk also permits CUDA Whisper FP16 alongside Qwen. Start it with `python scripts/serve_voice_qwen.py --context 32k --assets ./models --executable ./qwen4-sm120a/ninfer-serve`.

| Whisper / Qwen chunk | Free VRAM reported at Qwen startup | Whisper peak process VRAM¹ | Qwen prefill | Qwen generation |
| --- | ---: | ---: | ---: | ---: |
| CUDA FP16 / 512 | 3.11 GiB | 2,284 MiB | 2,169–2,394 tok/s | 121–175 tok/s |
| CUDA INT8 / 4,096 | 1.68 GiB | 1,324 MiB | 3,980–3,988 tok/s | 182–185 tok/s |

¹ Sampled during transcription and the retrieval run. Each row processed the same **32,752 fresh tokens**, recovered the expected reference and produced 128 tokens without truncation. Whisper remained resident and transcribed the recording again after retrieval. Rates span two fresh server launches per configuration, replayed in opposite order. The second launch used the public check command above. CPU compilation and weight downloads were active during this comparison. With INT8 and a 4,096-token chunk, measured **whole-card** memory reached **15,938 MiB**, leaving little headroom for another GPU application. An 8K profile or the smaller chunk gives the desktop more room.

With a 512-token chunk held fixed and Qwen idle, the two 40-clip Whisper runs in each precision took 7.70 and 7.77 s in FP16 versus 7.08 and 7.15 s in INT8. The second pair reversed the order. The speed advantage for INT8 was 8.7% in audio seconds per wall second, with 26 versus 29 word errors out of 943. Use `scripts/bench_speech.py --engine whisper-int8` and the LibriSpeech command above to repeat that comparison.
