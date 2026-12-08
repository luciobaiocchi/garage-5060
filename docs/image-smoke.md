# Image generation and editing on 16 GB

The current workstation target is **Krea 2 Turbo**. It uses a community Q4_K_M quantization of the 12B diffusion model, the Qwen3-VL-4B text encoder in Q4_K_M and the Wan 2.1 VAE specified by stable-diffusion.cpp. The three downloads total 9.28 GiB. Krea 3 is available through hosted inference. Krea 2 Turbo has downloadable weights for independent runs. [Krea 2 model card and license](https://huggingface.co/krea/Krea-2-Turbo) · [Krea 3 release](https://www.krea.ai/blog/introducing-krea-3) · [Pinned runtime recipe](https://github.com/leejet/stable-diffusion.cpp/blob/682da3a/examples/server/recipes/krea2-turbo.json) · [File hashes and revisions](../configs/images/artifacts.json)

## Results on the RTX 5060 Ti

Krea 2 Turbo generated each 1024 × 1024 image in **20.6–20.8 seconds** on 8 December 2026. Three of the four outputs met the predefined criteria. Open any sample to inspect it at full resolution. [Gallery](https://luciobaiocchi.github.io/garage-5060/#images)

| Sample | Visual check | End to end | Peak card VRAM |
| --- | --- | ---: | ---: |
| [Pears](assets/images/krea/count.webp) | Pass. Three separate yellow pears, all fully in frame. | 20.83 s | 11,345 MiB |
| [Mug and bottle](assets/images/krea/binding.webp) | Pass. The red mug is on the left and the blue bottle on the right, with a clear gap. | 20.64 s | 11,349 MiB |
| [Workshop sign](assets/images/krea/type.webp) | Miss. The words are correct and legible. The prompt required a single line and the sign uses two. | 20.67 s | 11,349 MiB |
| [Bicycle print](assets/images/krea/print.webp) | Pass. A side-on bicycle with two wheels, one orange sun, black ink and carved marks on cream paper. | 20.80 s | 11,353 MiB |

Each prompt ran once at seed 5060 in a fresh CUDA process. The model files had just been verified on SATA and the OS file cache was available. Prompt encoding took 0.68–0.69 s, eight Euler sampling steps took 17.73–17.91 s and VAE decoding took 1.24–1.26 s according to the runtime. Sampled process RSS peaked at 1,186 MiB. Whole-card VRAM includes the desktop. The 1024 px WebP previews are encoded from the original PNGs.

## Four visual checks

The [prompt file](../configs/images/smoke.json) contains the original English prompts and pass criteria. The suite uses 1024 × 1024, batch one and seed 5060. Krea runs three shared checks and a fourth printmaking prompt to test a different visual style. Inspect each PNG at full size.

| Test | Prompt or input | A passing image |
| --- | --- | --- |
| Count | Photograph three separate ripe yellow pears on an empty white table from above. | Exactly three fully visible yellow pears and no other fruit. |
| Attribute binding and position | Photograph a red ceramic mug on the left and a blue glass bottle on the right, with a gap. | The color, object and side all match on both objects. |
| Typography | An enamel sign reading **GARAGE OPEN**. | Exact uppercase text on one line, legible, with no extra lettering. |
| Printmaking | Create a black bicycle in front of one orange sun as a linocut on cream paper. | One bicycle in side view, two visible wheels, an orange sun, rough carved marks, two ink colors and no lettering. |

The count and binding tasks adapt dimensions from GenEval. The sign follows DrawBench’s written-text task, and the print tests stylistic and compositional constraints together. The FLUX and Qwen profiles retain a fourth local recolor check inspired by EditBench, using the [fixed input PNG](../configs/images/edit-input.png). The four results are diagnostic examples. An aggregate GenEval or DrawBench score requires the full corresponding benchmark. [GenEval](https://arxiv.org/abs/2310.11513) · [DrawBench](https://imagen.research.google/paper.pdf) · [EditBench](https://research.google/blog/imagen-editor-and-editbench-advancing-and-evaluating-text-guided-image-inpainting/)

## Prepare the models

The Linux fetch command requires Python 3.11+ and curl. Set the weights directory to an SSD with sufficient space. Each completed file is verified against the pinned SHA-256 and interrupted transfers can resume.

```bash
weights=./models/images
python3 scripts/image_smoke.py --assets "$weights" fetch krea
```

[FLUX.2 model](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) · [Qwen-Image-2.1 model](https://huggingface.co/Qwen/Qwen-Image-2.1) · [FLUX runtime instructions](https://github.com/leejet/stable-diffusion.cpp/blob/682da3a/docs/models/flux2.md) · [Qwen runtime instructions](https://github.com/leejet/stable-diffusion.cpp/blob/682da3a/docs/models/qwen_image_2.1.md)

## Replay a prompt on the RTX 5060 Ti

With a CUDA toolkit that supports compute capability 12.0, CMake, Ninja and a C++ compiler, build the pinned runtime. Run these commands from the Garage repository root. Place the build directory and the model weights on a drive with enough free space.

```bash
runtime=./runs/stable-diffusion.cpp
mkdir -p runs
git clone https://github.com/leejet/stable-diffusion.cpp "$runtime"
git -C "$runtime" checkout 682da3a5331d58b9b2a42e5374cfef77227441b7
git -C "$runtime" submodule update --init --recursive
cmake -S "$runtime" -B "$runtime/build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DSD_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=120 -DGGML_NATIVE=OFF
cmake --build "$runtime/build" --target sd-cli --parallel 4
sdcli="$runtime/build/bin/sd-cli"
```

Generate the pear photograph using the eight-step Euler preset with CFG 1. Omit `--case count` to run all four checks. Each request starts a new process and writes a PNG to `runs/image-smoke/<model>/<case>.png`. Wall time includes loading the models and writing the complete image. The telemetry command reports sampled memory for that request.

```bash
python3 scripts/image_smoke.py --assets "$weights" run krea --case count --executable "$sdcli"
python3 scripts/phase_metrics.py show --case image-krea-count
```

## Garage 5060 woodblock print

The gallery’s branding study pairs the card’s cooling fan with a vermilion sun and raked ink strokes on cream paper. Krea 2 Turbo rendered it in 21.5 seconds on the workstation. Use the same weights and executable as above to reproduce the artwork. [Full-size print](assets/images/krea/garage-5060.webp) · [Original prompt](assets/images/krea/garage-5060.txt)

```bash
"$sdcli" --diffusion-model "$weights/Krea-2-Turbo-Q4_K_M.gguf" \
    --llm "$weights/Qwen3VL-4B-Instruct-Q4_K_M.gguf" --vae "$weights/wan_2.1_vae.safetensors" \
    --steps 8 --cfg-scale 1 --sampling-method euler -W 1024 -H 1024 -s 5061 \
    -p "$(cat docs/assets/images/krea/garage-5060.txt)" -o garage-5060.png
```
