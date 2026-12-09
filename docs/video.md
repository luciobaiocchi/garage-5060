# Experimental video on the RTX 5060 Ti

Video generation is on hold. I’d skip it on this card for now. The clips and recipes below document the experiments.

## What other users recommend

The closest published test for our first model comes from Hakattekara. On an RTX 5060 Ti 16 GB, **Wan 2.2 TI2V-5B** took a median **547.8 s** to generate 121 frames at 704 × 1280 and 24 fps over 17 clips, using 20 steps in ComfyUI. The author excludes input preparation and final editing. [Owner’s measurements and settings](https://hakattekara.com/articles/rtx5060ti-16gb-what-you-can-do/)

| Candidate | Firsthand result | Why it matters on this workstation |
| --- | --- | --- |
| Wan 2.2 image-to-video | A 5060 Ti owner with 32 GB of system RAM reported 195.60 s from cold and 162.93 s on the second run for 81 frames at 480 × 480 with FP8 weights and a four-step LoRA. At 1280 × 720, the same user reported 740.69 s. [User's settings and timings](https://www.reddit.com/r/comfyui/comments/1r37x22/how_long_does_your_pc_take_to_render_a_480x480/) | Start with **TI2V-5B Q5_K_M**. It uses a single diffusion checkpoint and supports animating an existing image. The published timings describe a different Wan workflow. [Wan model card](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B) |
| LTX-2.3 distilled | A 5060 Ti owner with 64 GB of system RAM logged 11 min 49 s for a 20 s, 1600 × 896 clip with a Q8 distilled checkpoint and a two-stage workflow. Another reported about three minutes for a ten-second Q4 clip with the same GPU and 64 GB RAM. [Two-stage run](https://www.reddit.com/r/comfyui/comments/1rmexzd/ltx23_5060_ti_16_gb_performance_test/) · [Q4 report](https://www.reddit.com/r/StableDiffusion/comments/1rxtay2/optimised_ltx_23_for_my_rtx_3070_8gb_900x1600_20/) | A candidate for **synchronized audio and video**. Garage has 16 GB of system RAM, a quarter of those test machines. Verify loading, swap growth and time per clip locally before recommending it. [LTX model card](https://huggingface.co/Lightricks/LTX-2.3) |

## Underwater camera study

The camera sits near the gravel bed and looks through green water. Krea 2 Turbo generated the opening image at 960 × 576 with eight Euler steps, CFG 1 and seed 5067. The input was resized and centre-cropped to 832 × 480. [Keyframe prompt](assets/video/underwater-prompt.txt)

Wan 2.2 TI2V-5B Q5_K_M rendered two sequences of 81 frames at 16 fps with the pinned UMT5 Q4_K_M encoder and Wan 2.2 VAE. Both sequences used 20 Euler steps, flow shift 3, CFG 6 and temporal VAE tiling. The first seed was 5060. The final decoded frame from that segment conditioned the second segment with seed 5068. The edit drops the repeated boundary frame, for a total of 161 frames (10.06 s). The water color and lighting come from the generated footage.

Use the [pinned runtime and weights below](#replay-the-woodblock-koi). The replay starts from the [exact first frame](assets/video/underwater-input.png). The stereo edition uses the same water synthesis as the woodblock study, timed to the new movement.

```bash
bash scripts/wan_underwater.sh ./models/video ./runs/stable-diffusion.cpp/build/bin/sd-cli runs/video/underwater.mp4
python3 scripts/koi_water.py --underwater runs/video/underwater.wav
ffmpeg -i runs/video/underwater.mp4 -i runs/video/underwater.wav -map 0:v:0 -map 1:a:0 \
    -c:v copy -c:a aac -b:a 160k -movflags +faststart runs/video/underwater-water.mp4
```

[Underwater film](https://luciobaiocchi.github.io/garage-5060/video/underwater-water.mp4) · [Making-of](https://luciobaiocchi.github.io/garage-5060/video/underwater-process.mp4)

## Replay the woodblock koi

Krea 2 Turbo makes the first frame from a woodblock-print prompt. Wan takes that frame and animates the koi. The viewpoint is the stone bank of a shallow pond. Light reflected from the surface crosses the fish’s back as its tail beats. [Watch the woodblock film](https://luciobaiocchi.github.io/garage-5060/video/koi-water.mp4)

The finished clip runs **10.06 s** at **16 fps**. A final compositing pass gently refracts the submerged scene and adds pale reflections that move independently of the fish. The red silhouette remains quite sharp in places.

One RTX 5060 Ti 16 GB generated the first frame and video in **4 min 19 s** including model loading, live previews and MP4 encoding. Krea took 50.3 s and the Wan stage took 208.7 s. These times cover generation through the first MP4 encode. The surface finish and sound mix run afterward. Peak sampled total GPU memory during Wan was 13.32 GiB. The making-of compresses the run by 12× and closes with three seconds of the finished film. It includes four Krea previews and ten Wan previews, captured as the models ran.

Use the [pinned CUDA build](image-smoke.md#replay-a-prompt-on-the-rtx-5060-ti), FFmpeg with libx264, aria2, and Python with NumPy and SciPy for the surface finish. The downloads total 8.27 GiB. The manifest pins the three upstream revisions and SHA-256 digests. Wan 2.2 TI2V-5B uses the Wan **2.2** VAE.

```bash
weights=./models/video
mkdir -p "$weights"
aria2c -c --check-integrity=true --auto-file-renaming=false -d "$weights" \
    -i configs/video/wan2.2-5b.aria2
bash scripts/wan_video.sh "$weights" ./runs/stable-diffusion.cpp/build/bin/sd-cli runs/video/koi-wan.mp4
python3 scripts/koi_surface.py runs/video/koi-wan.mp4 runs/video/koi.mp4
```

The recipe uses 640 × 384 pixels, 161 frames at 16 fps, 20 Euler steps, CFG 6, flow shift 3 and seed 5060. It launches a fresh inference process for each clip. The output is an H.264 MP4 that opens in a browser.

### Recreate the first frame

The Wan replay uses the checked-in [640 × 384 first frame](assets/video/koi-input.png). To regenerate it from scratch, follow the [Krea setup](image-smoke.md#replay-a-prompt-on-the-rtx-5060-ti) and point `krea_weights` at that model directory. The keyframe uses a 960 × 576 canvas and seed 5061.

```bash
mkdir -p runs/video
"$sdcli" --diffusion-model "$krea_weights/Krea-2-Turbo-Q4_K_M.gguf" \
    --llm "$krea_weights/Qwen3VL-4B-Instruct-Q4_K_M.gguf" \
    --vae "$krea_weights/wan_2.1_vae.safetensors" \
    --steps 8 --cfg-scale 1 --sampling-method euler -W 960 -H 576 -s 5061 \
    -p "$(cat docs/assets/video/koi-prompt.txt)" -o runs/video/koi-source.png
ffmpeg -nostdin -i runs/video/koi-source.png -vf scale=640:384:flags=lanczos \
    -frames:v 1 runs/video/koi-input.png
```

To animate your regenerated PNG, export `GARAGE_WAN_FIRST_FRAME=runs/video/koi-input.png` before invoking the Wan replay. To enable the native live preview, export `GARAGE_WAN_PREVIEW_DIR=runs/video/preview`. The runtime replaces `wan-preview.avi` after every second denoising step. For the [making-of film](https://luciobaiocchi.github.io/garage-5060/video/koi-process.mp4), a file-close watcher copied each completed preview and recorded its elapsed time. The keyframe stage uses `--preview proj --preview-interval 2 --preview-path 'runs/video/key-%03d.png'`. Both stages show native latent projections, which are coarser than the final VAE output.

### Add the water sounds

The woodblock sound edition adds a synthesized stereo current with eight soft ripples timed to turns in the koi’s silhouette. The silent film and the making-of are also available. [Water edition](https://luciobaiocchi.github.io/garage-5060/video/koi-water.mp4) · [Silent master](https://luciobaiocchi.github.io/garage-5060/video/koi.mp4)

With NumPy, SciPy and FFmpeg installed, run the following commands after rendering the clip. The sound design uses a fixed random seed at 48 kHz. FFmpeg copies the original video stream.

```bash
python3 scripts/koi_water.py runs/video/koi-water.wav
ffmpeg -i runs/video/koi.mp4 -i runs/video/koi-water.wav \
    -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 160k \
    -movflags +faststart runs/video/koi-water.mp4
```

## Under the cherry tree · river ambience

The featured picture is the ten-second, reference-conditioned Wan 2.1 VACE 1.3B Q8_0 take at 608 × 352. Wan generated every one of its 161 frames. To recreate the silent picture, use the spring recipe’s `native` mode and supply the resulting film as `selected-film.mp4` below. [Native render recipe](../experiments/pi-blender/torii/README.md#extend-the-take-into-spring) · [Watch the 105-frame focus experiment](https://luciobaiocchi.github.io/garage-5060/video/spring-focus-study.mp4)

AudioLDM-S-Full-v2 generated the sound of a shallow stream on the workstation’s Ryzen 5 3600. The prompt describes a babbling brook with water trickling over rocks. This is a continuous field-recording-style ambience generated from text, independent of the boat’s waypoints. The video model renders the picture on the RTX 5060 Ti.

The audio run used Python 3.12, CPU PyTorch, Diffusers 0.35.2, Transformers 4.52.4 and SoundFile. The weights live on the SATA drive. Cache the pinned revision with the Hugging Face CLI before running offline.

```bash
hf download cvssp/audioldm-s-full-v2 --revision feeb3d14203495a4b6ac0893cbdedb2159b4819c \
    --include '*.json' '*.txt' '*.safetensors' --local-dir models/audioldm-s-full-v2
```

Generate the selected 16 kHz mono take with seed 5063. The script runs 25 DDIM steps at guidance scale 2.5. Its prompt is “The sound of a babbling brook. Water splashes and trickles continuously over rocks in a small stream.” The selected take used an empty negative prompt.

```bash
python3 scripts/river_ambience.py models/audioldm-s-full-v2 river.wav --seed 5063
ffmpeg -i selected-film.mp4 -i river.wav -map 0:v:0 -map 1:a:0 -c:v copy \
    -af 'loudnorm=I=-25:TP=-2:LRA=7,aresample=48000,atrim=end_sample=483000,asetpts=N/SR/TB,afade=t=in:d=0.25,afade=t=out:st=9.7125:d=0.35' \
    -c:a aac -b:a 96k -movflags +faststart -movie_timescale 48000 spring-river.mp4
```

We compared five local sound takes at the same playback level. YAMNet’s two highest mean labels for the selected take were water and stream. Other seeds produced ticking or rattling classifications. The model generates the whole sound bed from text. The mix trims it to the picture and applies a short fade at each end. The AudioLDM model card lists CC BY-NC-SA 4.0 for the weights. [Pinned AudioLDM checkpoint](https://huggingface.co/cvssp/audioldm-s-full-v2/tree/feeb3d14203495a4b6ac0893cbdedb2159b4819c) · [YAMNet classifier](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet)
