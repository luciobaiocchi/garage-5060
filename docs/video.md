# Local video on the RTX 5060 Ti

## What other users recommend

The closest published test for our first model comes from Hakattekara. On an RTX 5060 Ti 16 GB, **Wan 2.2 TI2V-5B** took a median **547.8 s** to generate 121 frames at 704 × 1280 and 24 fps over 17 clips, using 20 steps in ComfyUI. The author excludes input preparation and final editing. [Owner’s measurements and settings](https://hakattekara.com/articles/rtx5060ti-16gb-what-you-can-do/)

| Candidate | Firsthand result | Why it matters on this workstation |
| --- | --- | --- |
| Wan 2.2 image-to-video | A 5060 Ti owner with 32 GB of system RAM reported 195.60 s from cold and 162.93 s on the second run for 81 frames at 480 × 480 with FP8 weights and a four-step LoRA. At 1280 × 720, the same user reported 740.69 s. [User's settings and timings](https://www.reddit.com/r/comfyui/comments/1r37x22/how_long_does_your_pc_take_to_render_a_480x480/) | Start with **TI2V-5B Q5_K_M**. It uses a single diffusion checkpoint and supports animating an existing image. The published timings describe a different Wan workflow. [Wan model card](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B) |
| LTX-2.3 distilled | A 5060 Ti owner with 64 GB of system RAM logged 11 min 49 s for a 20 s, 1600 × 896 clip with a Q8 distilled checkpoint and a two-stage workflow. Another reported about three minutes for a ten-second Q4 clip with the same GPU and 64 GB RAM. [Two-stage run](https://www.reddit.com/r/comfyui/comments/1rmexzd/ltx23_5060_ti_16_gb_performance_test/) · [Q4 report](https://www.reddit.com/r/StableDiffusion/comments/1rxtay2/optimised_ltx_23_for_my_rtx_3070_8gb_900x1600_20/) | A candidate for **synchronized audio and video**. Garage has 16 GB of system RAM, a quarter of those test machines. Verify loading, swap growth and time per clip locally before recommending it. [LTX model card](https://huggingface.co/Lightricks/LTX-2.3) |

## Replay the Wan camera move

The input is the [red mug and blue bottle](assets/images/krea/binding.webp) generated on this card. The prompt asks for a slow camera push toward two stationary objects. Check whether both objects enlarge gradually, retain their colors and shapes, and stay on the original sides of the frame throughout the shot. The clip is silent.

Use the [pinned CUDA build](image-smoke.md#replay-a-prompt-on-the-rtx-5060-ti), FFmpeg with libx264, and aria2. The downloads total 8.27 GiB. The manifest pins the three upstream revisions and SHA-256 digests. Wan 2.2 TI2V-5B uses the Wan **2.2** VAE.

```bash
weights=./models/video
mkdir -p "$weights"
aria2c -c --check-integrity=true --auto-file-renaming=false -d "$weights" \
    -i configs/video/wan2.2-5b.aria2
bash scripts/wan_video.sh "$weights" ./runs/stable-diffusion.cpp/build/bin/sd-cli runs/video/mug-and-bottle.mp4
```

The recipe uses 512 × 512 pixels, 49 frames at 24 fps, 20 Euler steps, CFG 6, flow shift 3 and seed 5060. It launches a fresh inference process for each clip. The output is an H.264 MP4 that opens in a browser.
