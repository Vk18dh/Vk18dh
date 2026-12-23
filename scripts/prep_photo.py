#!/usr/bin/env python3
"""
Prepare a portrait photo for crisp monochrome ASCII conversion:
  1. Remove background with rembg (optional; falls back cleanly if --no-rembg
     or if the image already has transparency / rembg isn't installed)
  2. Bilateral-smooth skin/background noise while keeping sharp edges
  3. Apply CLAHE local contrast so flatly lit faces keep real highlights/shadows
  4. Slightly darken fine dark ridges (eyes, glasses, hair, smile)
  5. Composite onto pure white and crop square around the subject

Usage:
    python scripts/prep_photo.py source-photo.jpg [source-prepped.png]
    python scripts/prep_photo.py --no-rembg source-photo.png
"""
import os
import sys

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_IN = os.path.join(HERE, "..", "source-photo.png")
DEFAULT_OUT = os.path.join(HERE, "..", "source-prepped.png")

LINE_WEIGHT = 0.45


def isolate_subject(img, use_rembg=True):
    rgba = img.convert("RGBA")
    alpha = np.array(rgba.split()[-1])
    if alpha.min() < 250:
        # Image already carries an alpha cutout.
        return rgba

    if use_rembg:
        try:
            from rembg import remove

            return remove(rgba)
        except ImportError:
            print(
                "note: rembg is not installed; keeping original background. "
                "Install scripts/requirements-portrait.txt for automatic background removal.",
                file=sys.stderr,
            )
    return rgba


def prep(inp_path, out_path, use_rembg=True):
    img = Image.open(inp_path)
    cut = isolate_subject(img, use_rembg=use_rembg)
    rgb = np.array(cut.convert("RGB"))
    alpha = np.array(cut.split()[-1])
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    # Bilateral smooth removes texture noise without blurring contours.
    smooth = gray
    for _ in range(2):
        smooth = cv2.bilateralFilter(smooth, 9, 35, 9)

    # CLAHE boosts local facial contrast.
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    enhanced = clahe.apply(smooth)

    fg_mask = alpha > 128
    lo, hi = np.percentile(enhanced[fg_mask] if fg_mask.any() else enhanced, [2, 95])
    denom = max(float(hi - lo), 1.0)
    tone = np.clip((enhanced.astype(np.float32) - lo) / denom, 0.0, 1.0)

    # Subtle Difference-of-Gaussians keeps eyelids, brows, and frames crisp.
    fine = cv2.GaussianBlur(smooth, (0, 0), 1.4).astype(np.float32)
    coarse = cv2.GaussianBlur(smooth, (0, 0), 5.5).astype(np.float32)
    lines = np.clip((coarse - fine) / 42.0, 0.0, 1.0)
    out = np.clip(tone - LINE_WEIGHT * lines, 0.0, 1.0) * 255.0

    # Composite onto pure white so background maps to spaces.
    mask = cv2.GaussianBlur(alpha.astype(np.float32) / 255.0, (0, 0), 1.0)
    out = out * mask + 255.0 * (1.0 - mask)

    # Square crop around the subject (or full image if opaque).
    ys, xs = np.where(alpha > 20)
    if len(xs) > 0 and alpha.min() < 250:
        side = max(int(xs.max() - xs.min()), int(ys.max() - ys.min())) + 60
        cx, cy = int((xs.min() + xs.max()) // 2), int((ys.min() + ys.max()) // 2)
        canvas = np.full((side, side), 255, dtype=np.uint8)
        x0, y0 = cx - side // 2, cy - side // 2
        sx0, sy0 = max(x0, 0), max(y0, 0)
        sx1, sy1 = min(x0 + side, out.shape[1]), min(y0 + side, out.shape[0])
        canvas[sy0 - y0 : sy1 - y0, sx0 - x0 : sx1 - x0] = out[sy0:sy1, sx0:sx1].astype(np.uint8)
    else:
        h, w = out.shape
        side = min(h, w)
        x0, y0 = (w - side) // 2, (h - side) // 2
        canvas = out[y0 : y0 + side, x0 : x0 + side].astype(np.uint8)

    Image.fromarray(canvas, mode="L").save(out_path)
    print(f"wrote {out_path} ({canvas.shape[1]}x{canvas.shape[0]})")


def main():
    args = [a for a in sys.argv[1:] if a != "--no-rembg"]
    use_rembg = "--no-rembg" not in sys.argv[1:]
    inp = args[0] if len(args) > 0 else DEFAULT_IN
    out = args[1] if len(args) > 1 else DEFAULT_OUT
    if not os.path.exists(inp):
        print(f"Input image not found: {inp}", file=sys.stderr)
        sys.exit(1)
    prep(inp, out, use_rembg=use_rembg)


if __name__ == "__main__":
    main()
