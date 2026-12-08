"""Transcribe an audio file or synthesize English speech on a single workstation."""

import argparse
from pathlib import Path


ASR_ENGINES = ("whisper", "whisper-int8", "parakeet")


def cpu_options():
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = 6
    options.inter_op_num_threads = 1
    return options


def read_audio(path):
    from math import gcd

    import soundfile as sf
    from scipy.signal import resample_poly

    samples, rate = sf.read(path, dtype="float32", always_2d=True)
    mono = samples.mean(axis=1)
    if rate == 16000:
        return mono
    divisor = gcd(rate, 16000)
    return resample_poly(mono, 16000 // divisor, rate // divisor)


def load_asr(engine, assets):

    if engine in ("whisper", "whisper-int8"):
        from faster_whisper import WhisperModel

        compute_type = "int8_float16" if engine == "whisper-int8" else "float16"
        model = WhisperModel(str(assets / "whisper"), device="cuda", compute_type=compute_type)

        def transcribe(path):
            segments, _ = model.transcribe(read_audio(path), language="en", beam_size=1)
            return " ".join(segment.text.strip() for segment in segments)

    else:
        import onnx_asr

        model = onnx_asr.load_model(
            "nemo-parakeet-tdt-0.6b-v3", path=assets / "parakeet",
            quantization="int8", providers=["CPUExecutionProvider"], sess_options=cpu_options(),
        )

        def transcribe(path):
            return model.recognize(read_audio(path), sample_rate=16000)

    return transcribe


def load_tts(engine, assets):
    if engine == "kokoro":
        import onnxruntime as ort
        from kokoro_onnx import Kokoro

        folder = assets / "kokoro"
        session = ort.InferenceSession(
            str(folder / "kokoro-v1.0.onnx"), cpu_options(), providers=["CPUExecutionProvider"]
        )
        model = Kokoro.from_session(session, str(folder / "voices-v1.0.bin"))

        def synthesize(text):
            return model.create(text, voice="af_sarah", speed=1.0, lang="en-us")

    else:
        from tempfile import TemporaryDirectory

        import torch
        import yaml
        from pocket_tts import TTSModel
        from pocket_tts.utils.config import CONFIGS_DIR

        torch.set_num_threads(6)
        torch.manual_seed(0)
        folder = (assets / "pocket").resolve()
        config = yaml.safe_load((CONFIGS_DIR / "english.yaml").read_text())
        config["weights_path"] = str(folder / "model.safetensors")
        config["weights_path_without_voice_cloning"] = None
        config["flow_lm"]["lookup_table"]["tokenizer_path"] = str(folder / "tokenizer.json")
        with TemporaryDirectory() as work:
            path = Path(work) / "english.yaml"
            path.write_text(yaml.safe_dump(config))
            model = TTSModel.load_model(config=path)
        voice = model.get_state_for_audio_prompt(folder / "alba.safetensors")

        def synthesize(text):
            audio = model.generate_audio(voice, text)
            return audio.detach().cpu().numpy(), model.sample_rate

    return synthesize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=Path("models/speech"))
    tasks = parser.add_subparsers(dest="task", required=True)
    stt = tasks.add_parser("stt")
    stt.add_argument("--engine", choices=ASR_ENGINES, required=True)
    stt.add_argument("audio", type=Path)
    tts = tasks.add_parser("tts")
    tts.add_argument("--engine", choices=["kokoro", "pocket"], required=True)
    tts.add_argument("text")
    tts.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.task == "stt":
        print(load_asr(args.engine, args.assets)(args.audio))
    else:
        import soundfile as sf

        samples, rate = load_tts(args.engine, args.assets)(args.text)
        sf.write(args.output, samples, rate, format="WAV", subtype="PCM_16")


if __name__ == "__main__":
    main()
