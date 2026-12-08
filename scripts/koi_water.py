"""Render the stereo water foley for the 161-frame koi films."""
import argparse
import wave

import numpy as np
from scipy.signal import butter, sosfilt


RATE = 48000
DURATION = 161 / 16

# (seconds, strength, horizontal position) at turns in the vermilion silhouette.
STROKES = (
    (0.8750, 0.88, 0.48), (2.8125, 0.88, 0.50), (4.0625, 1.00, 0.47),
    (5.1250, 0.72, 0.42), (6.3125, 0.94, 0.39), (7.1875, 0.97, 0.40),
    (8.5625, 0.52, 0.40), (9.6875, 0.67, 0.42),
)


UNDERWATER_STROKES = ((3.0625, 0.25, 0.30), (5.25, 0.46, 0.42),
                      (6.125, 0.51, 0.50), (8.4375, 1.0, 0.67))


def render(strokes=STROKES):
    rng = np.random.default_rng(5060)
    t = np.arange(round(RATE * DURATION)) / RATE

    def water_noise(count, low, high):
        band = butter(2, (low, high), btype="bandpass", fs=RATE, output="sos")
        noise = sosfilt(band, rng.normal(size=count))
        return noise / np.sqrt(np.mean(noise ** 2))

    # A shallow current with a shared centre and quieter independent banks.
    bed = water_noise(len(t), 250, 2100)
    mix = np.column_stack([0.75 * bed + 0.45 * water_noise(len(t), 520, 3300)
                           for _ in range(2)])
    knots = np.arange(0, DURATION + 0.25, 0.25)
    envelope = np.interp(t, knots, rng.uniform(0.65, 1, len(knots)))
    mix *= (0.018 * envelope)[:, None]

    def place(sound, start, pan):
        offset = round(start * RATE)
        n = min(len(sound), len(t) - offset)
        if n > 0:
            gains = np.array([np.cos(pan * np.pi / 2), np.sin(pan * np.pi / 2)])
            mix[offset:offset+n] += sound[:n, None] * gains

    for start, strength, pan in strokes:
        u = np.arange(round(RATE * 0.65)) / RATE
        lap = water_noise(len(u), 380, 2600)
        swell = (1 - np.exp(-u / 0.055)) * np.exp(-u / 0.16)
        place(0.083 * strength * lap * swell, start - 0.1, pan)

    # Brief, irregular bubble resonances in the current and in each small wake.
    arrival = list(rng.uniform(0, DURATION, 390))
    for start, strength, _ in strokes:
        arrival.extend(start + rng.exponential(0.11, round(35 * strength)))
    u = np.arange(round(RATE * 0.055)) / RATE
    for start in arrival:
        pitch = np.exp(rng.uniform(np.log(520), np.log(2800)))
        decay = rng.uniform(0.003, 0.010)
        bubble = np.sin(2 * np.pi * pitch * (u + 2.8 * u**2))
        bubble *= (1 - np.exp(-u / 0.0015)) * np.exp(-u / decay)
        place(rng.uniform(0.012, 0.055) * bubble, start, rng.uniform(0.23, 0.77))

    fade = np.minimum(np.clip(t / 0.40, 0, 1), np.clip((DURATION - t) / 0.55, 0, 1))
    return 1.58 * mix * np.sin(fade * np.pi / 2)[:, None] ** 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", help="destination stereo WAV")
    parser.add_argument("--underwater", action="store_true", help="use cues from the submerged camera shot")
    args = parser.parse_args()
    with wave.open(args.wav, "wb") as audio:
        audio.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        audio.writeframes((np.clip(render(UNDERWATER_STROKES if args.underwater else STROKES), -1, 1) * 32767).round().astype("<i2").tobytes())
