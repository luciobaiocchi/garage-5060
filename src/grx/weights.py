"""Pinned artifact manifests for media inference workers."""
import json

from .catalog import ROOT

CONFIG = ROOT / "configs"
ENCODER = "umt5-xxl-encoder-Q4_K_M.gguf"
WAN22 = ("Wan2.2-TI2V-5B-Q5_K_M.gguf", ENCODER, "wan2.2_vae.safetensors")
VACE = ("wan2.1-v3-vace-1.3b-q8_0.gguf", ENCODER, "wan_2.1_vae.safetensors")


def catalog(group):
    return json.loads((CONFIG / group / "artifacts.json").read_text())


def media_files(task, model):
    if task in ("tts", "stt"):
        group = "whisper" if model == "whisper-int8" else model
        return {f"{group}/{name}": item for name, item in catalog("speech")[group].items()}
    if task == "audio":
        return catalog("audio")
    krea = {item["name"]: item for item in catalog("images")["krea"].values()}
    if task == "image":
        return krea
    video = catalog("video") | krea
    return {name: video[name] for name in (VACE if model == "vace" else WAN22)}
