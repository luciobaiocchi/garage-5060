"""Composite a translucent, refracting water surface over the fixed pond shot."""
import subprocess
import sys

import numpy as np
from scipy.ndimage import map_coordinates


def finish(source, output):
    w, h, fps = 640, 384, 16
    decode = ["ffmpeg", "-v", "error", "-i", source, "-map", "0:v:0", "-f",
              "rawvideo", "-pix_fmt", "rgb24", "-threads", "1", "-"]
    encode = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pixel_format",
              "rgb24", "-video_size", f"{w}x{h}", "-framerate", str(fps), "-i", "-",
              "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
              "-movflags", "+faststart", output]
    y, x = np.indices((h, w), dtype=np.float32)
    # Fade the surface over the near stone bank in the lower left of this shot.
    water = np.clip((250 + 0.21 * x - y) / 22, 0, 1)
    water *= np.clip((y - 64 + 0.20 * x) / 30, 0, 1)
    sky = np.array([202, 221, 214], dtype=np.float32)
    with subprocess.Popen(decode, stdout=subprocess.PIPE) as reader, \
            subprocess.Popen(encode, stdin=subprocess.PIPE) as writer:
        frame_number = 0
        while raw := reader.stdout.read(w * h * 3):
            frame = np.frombuffer(raw, np.uint8).reshape(h, w, 3)
            t = frame_number / fps
            swell = y / 15 + x / 122 + 1.6 * np.sin(x / 130 - t * 0.55) - t * 1.13
            chop = y / 7.7 - x / 188 + 1.2 * np.sin(x / 72 + t * 0.38) + t * 1.54
            slope = np.cos(swell) + 0.45 * np.cos(chop)
            coords = [y + 1.9 * water * slope, x + water * np.sin(chop)]
            refracted = np.stack([map_coordinates(frame[:, :, c], coords, order=1,
                                                  mode="nearest") for c in range(3)], axis=-1)
            # Pale grazing reflections move independently of the vermilion silhouette.
            glint = np.clip((slope - 0.7) / 0.75, 0, 1) ** 2
            veil = water * (0.09 + 0.40 * glint)
            rgb = refracted * (1 - veil[:, :, None]) + sky * veil[:, :, None]
            writer.stdin.write(np.rint(rgb).astype(np.uint8).tobytes())
            frame_number += 1
        writer.stdin.close()
        if reader.wait() or writer.wait() or frame_number != 161:
            raise RuntimeError("The surface pass requires the complete 161-frame pond shot")


if __name__ == "__main__":
    finish(*sys.argv[1:])
