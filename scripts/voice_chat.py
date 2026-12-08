"""Answer a spoken English question with a local chat model and save its spoken reply."""

import argparse
import json
import os
from pathlib import Path
from time import perf_counter
from urllib.request import Request, urlopen

from phase_metrics import observe
from speech import ASR_ENGINES, load_asr, load_tts


def ask(endpoint, model, transcript):
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Answer the user in one short spoken English sentence."},
            {"role": "user", "content": transcript},
        ],
        "temperature": 0, "max_tokens": 96, "cache_prompt": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    request = Request(endpoint.rstrip("/") + "/v1/chat/completions",
                      data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=120) as response:
        result = json.load(response)
    answer = result["choices"][0]["message"]["content"].strip()
    if not answer:
        raise ValueError("The chat server returned an empty spoken reply")
    return answer


def run(args):
    import soundfile as sf

    case = f"voice-chat-{args.stt}-{args.tts}"
    with observe(case, "voice-chat", os.getpid()) as meter:
        meter.phase("load")
        start = perf_counter()
        transcribe = load_asr(args.stt, args.assets)
        synthesize = load_tts(args.tts, args.assets)
        load = perf_counter() - start
        for index in range(args.repeat):
            meter.phase("request")
            start = perf_counter()
            transcript = transcribe(args.input)
            after_stt = perf_counter()
            if not transcript.strip():
                raise ValueError("No speech recognized")
            answer = ask(args.endpoint, args.model, transcript)
            after_llm = perf_counter()
            samples, rate = synthesize(answer)
            sf.write(args.output, samples, rate, format="WAV", subtype="PCM_16")
            end = perf_counter()
            print(json.dumps({
                "turn": index + 1, "stt": args.stt, "llm": args.model, "tts": args.tts,
                "transcript": transcript, "answer": answer, "load_s": load,
                "stt_s": after_stt - start, "llm_s": after_llm - after_stt,
                "tts_and_write_s": end - after_llm, "turn_s": end - start,
                "reply_audio_s": len(samples) / rate,
            }), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=Path("models/speech"))
    parser.add_argument("--stt", choices=ASR_ENGINES, required=True)
    parser.add_argument("--tts", choices=("kokoro", "pocket"), required=True)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18087")
    parser.add_argument("--model", default="qwen4-35b-a3b")
    parser.add_argument("--repeat", type=int, default=1, help="Reuse loaded models and replace output on each turn")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    if args.input.resolve() == args.output.resolve():
        parser.error("Choose a different path for the reply")
    run(args)
