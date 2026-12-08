"""Generate river ambience with local AudioLDM weights for the spring film."""
import argparse
from pathlib import Path

import soundfile as sf
import torch
from diffusers import AudioLDMPipeline


PROMPT = ("The sound of a babbling brook. Water splashes and trickles continuously "
          "over rocks in a small stream.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--prompt", default=PROMPT)
    parser.add_argument("--negative", default="")
    parser.add_argument("--threads", type=int, default=5)
    args = parser.parse_args()
    if args.output.exists() or args.threads < 1:
        parser.error("Choose a new output file and a positive CPU thread count.")

    torch.set_num_threads(args.threads)
    model = AudioLDMPipeline.from_pretrained(str(args.weights), local_files_only=True, use_safetensors=True)
    with torch.inference_mode():
        audio = model(
            args.prompt, negative_prompt=args.negative or None,
            generator=torch.Generator("cpu").manual_seed(args.seed),
            num_inference_steps=25, guidance_scale=2.5, audio_length_in_s=10.24,
        ).audios[0]
    sf.write(args.output, audio, model.vocoder.config.sampling_rate, subtype="FLOAT")


if __name__ == "__main__":
    main()
