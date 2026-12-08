"""Small, speaker-balanced English speech replay for Garage 5060."""

import argparse
import json
import os
from pathlib import Path
import re
from statistics import median
from time import perf_counter

import soundfile as sf

from phase_metrics import observe
from speech import load_asr, load_tts


SENTENCES = (
    "Please bring the green folder to the meeting room.",
    "At nine thirty, Nora will read the last three pages.",
    "The microphone is ready. Could you repeat the address?",
    "On Thursday, we shipped twelve boxes to North Carolina.",
)


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace("'", "").replace("’", ""))


def word_errors(reference, hypothesis):
    previous = list(range(len(hypothesis) + 1))
    for i, word in enumerate(reference, 1):
        row = [i]
        for j, other in enumerate(hypothesis, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j - 1] + (word != other)))
        previous = row
    return previous[-1]


def librispeech(folder):
    cases = []
    for speaker in sorted(folder.iterdir()):
        if not speaker.is_dir():
            continue
        transcript = min(speaker.glob("*/*.trans.txt"))
        key, reference = transcript.read_text().splitlines()[0].split(maxsplit=1)
        cases.append((transcript.with_name(key + ".flac"), reference))
    if not cases:
        raise ValueError(f"No LibriSpeech speakers under {folder}")
    return cases


def score_synthesis(assets, engine, folder):
    transcribe = load_asr("parakeet", assets)
    errors = 0
    count = 0
    for i, sentence in enumerate(SENTENCES):
        reference = words(sentence)
        hypothesis = transcribe(folder / f"{engine}-{i}.wav")
        errors += word_errors(reference, words(hypothesis))
        count += len(reference)
    return {"scorer": "parakeet", "word_errors": errors, "reference_words": count}


def run(args):
    asr = args.engine in ("whisper", "parakeet")
    if args.roundtrip:
        if asr or not args.wav_dir or args.clips:
            raise ValueError("--roundtrip requires a TTS engine and --wav-dir from an earlier run")
        print(json.dumps(score_synthesis(args.assets, args.engine, args.wav_dir), indent=2))
        return
    if asr and args.clips is None:
        raise ValueError("ASR requires --clips pointing to LibriSpeech/test-clean")
    if not asr and args.clips is not None:
        raise ValueError("--clips only applies to ASR")
    cases = librispeech(args.clips) if asr else list(enumerate(SENTENCES))
    seconds = []
    durations = []
    errors = total_words = 0
    with observe("speech-" + args.engine, args.engine, os.getpid()) as meter:
        meter.phase("load")
        start = perf_counter()
        model = (load_asr if asr else load_tts)(args.engine, args.assets)
        load_seconds = perf_counter() - start
        meter.phase("warmup")
        model(cases[0][0] if asr else "Hello.")
        meter.phase("request")
        for key, reference in cases:
            start = perf_counter()
            if asr:
                hypothesis = model(key)
                seconds.append(perf_counter() - start)
                durations.append(sf.info(key).duration)
                ref_words = words(reference)
                errors += word_errors(ref_words, words(hypothesis))
                total_words += len(ref_words)
            else:
                audio, rate = model(reference)
                seconds.append(perf_counter() - start)
                durations.append(len(audio) / rate)
                if args.wav_dir:
                    args.wav_dir.mkdir(parents=True, exist_ok=True)
                    sf.write(args.wav_dir / f"{args.engine}-{key}.wav", audio, rate)
    result = dict(engine=args.engine, cases=len(cases), load_seconds=load_seconds,
                  audio_seconds=sum(durations), wall_seconds=sum(seconds),
                  realtime_speed=sum(durations) / sum(seconds), median_request_seconds=median(seconds))
    if asr:
        result.update(word_errors=errors, reference_words=total_words, wer=errors / total_words)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--engine", choices=("whisper", "parakeet", "kokoro", "pocket"), required=True)
    parser.add_argument("--clips", type=Path)
    parser.add_argument("--wav-dir", type=Path)
    parser.add_argument("--roundtrip", action="store_true", help="Score existing WAVs with Parakeet")
    run(parser.parse_args())
