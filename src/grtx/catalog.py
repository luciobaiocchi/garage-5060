"""Tasks, model labels and setup guides shown by the terminal."""
from dataclasses import dataclass
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE if (PACKAGE / "scripts").is_dir() else PACKAGE.parents[1]
GUIDES = "https://github.com/luciobaiocchi/garage-5060/blob/main/"


@dataclass(frozen=True)
class Task:
    tab: str
    title: str
    models: dict[str, str]
    guide: str
    directory: str
    suffix: str = ""


TASKS = {
    "chat": Task("Chat", "Chat", {"qwen4": "Qwen4-35B-A3B", "inkling": "Inkling 2 Mini"},
                 "docs/guides.md#interactive-terminal-chat", ""),
    "stt": Task("STT", "Transcribe a recording", {
        "parakeet": "Parakeet · CPU · 25.3× real time",
        "whisper": "Whisper Turbo · GPU FP16 · 48.6× real time",
        "whisper-int8": "Whisper Turbo · GPU INT8/FP16",
    }, "docs/speech.md", "speech"),
    "tts": Task("TTS", "Read text aloud", {
        "kokoro": "Kokoro · Sarah · CPU · 3.57× real time",
        "pocket": "Pocket TTS · Alba · CPU · 2.97× real time",
    }, "docs/speech.md", "speech", ".wav"),
    "image": Task("Image", "Generate an image", {"krea": "Krea 2 Turbo · 1024 × 1024"},
                  "docs/image-smoke.md", "images", ".png"),
    "video": Task("Video", "Animate a shot (experimental)", {
        "wan22": "Wan 2.2 · from a still · 10 seconds",
        "vace": "Wan VACE · from depth frames · 2 seconds",
    }, "docs/video.md", "video", ".mp4"),
    "audio": Task("Sound", "Generate a sound", {"audioldm": "AudioLDM · CPU · 10 seconds"},
                  "docs/video.md#under-the-cherry-tree--river-ambience", "audioldm-s-full-v2", ".wav"),
}


def guide(task, model=None):
    if model == "vace":
        return GUIDES + "experiments/pi-blender/"
    return GUIDES + TASKS[task].guide
