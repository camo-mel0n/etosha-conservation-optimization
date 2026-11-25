import os
import numpy as np
import pandas as pd
from PIL import Image

# =========================================================
# CONFIG
# =========================================================

MAP_PATH = "data/raw/moisture_map.png"
LEGEND_PATH = "data/raw/moisture_legend.png"
SAMPLE_STEP = 1
FLIP_LEGEND = False  # set True if the legend is vertically reversed


# =========================================================
# HELPERS
# =========================================================


def make_output_csv_name(map_path, legend_path, suffix="_pixel_values.csv"):
    map_base = os.path.splitext(os.path.basename(map_path))[0]
    legend_base = os.path.splitext(os.path.basename(legend_path))[0]
    return f"{map_base}__from__{legend_base}{suffix}"


def load_rgb(path):
    return np.array(Image.open(path).convert("RGB"))


def extract_vertical_legend_colors(legend_img):
    """
    Assumes legend image is mostly the vertical color bar.
    Uses a narrow strip around the center and averages each row.
    """
    h, w, _ = legend_img.shape
    half_strip = max(1, w // 10)
    x1 = max(0, w // 2 - half_strip)
    x2 = min(w, w // 2 + half_strip)
    strip = legend_img[:, x1:x2, :]
    colors = strip.mean(axis=1).astype(np.uint8)
    return colors


def build_legend_table(legend_img, flip=False):
    legend_colors = extract_vertical_legend_colors(legend_img)
    if flip:
        legend_colors = legend_colors[::-1]
    legend_values = np.linspace(0.0, 1.0, len(legend_colors))
    return legend_colors, legend_values


def map_rgb_to_value(rgb_pixels, legend_colors, legend_values):
    """
    rgb_pixels: shape (N, 3)
    legend_colors: shape (M, 3)
    """
    dists = np.sum(
        (rgb_pixels[:, None, :].astype(float) - legend_colors[None, :, :].astype(float))
        ** 2,
        axis=2,
    )
    idx = np.argmin(dists, axis=1)
    return legend_values[idx]


def image_to_pixel_csv(map_path, legend_path, sample_step=10, flip_legend=False):
    map_img = load_rgb(map_path)
    legend_img = load_rgb(legend_path)

    legend_colors, legend_values = build_legend_table(legend_img, flip=flip_legend)

    h, w, _ = map_img.shape
    rows = []

    for py in range(0, h, sample_step):
        for px in range(0, w, sample_step):
            rgb = map_img[py, px, :]
            value = map_rgb_to_value(rgb.reshape(1, 3), legend_colors, legend_values)[0]

            rows.append(
                {
                    "px": int(px),
                    "py": int(py),
                    "value": float(value),
                    "r": int(rgb[0]),
                    "g": int(rgb[1]),
                    "b": int(rgb[2]),
                    "img_w": int(w),
                    "img_h": int(h),
                }
            )

    out_csv = make_output_csv_name(map_path, legend_path, suffix="_pixel_values.csv")
    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)
    print(f"Saved {out_csv} with {len(df)} rows")


if __name__ == "__main__":
    image_to_pixel_csv(
        map_path=MAP_PATH,
        legend_path=LEGEND_PATH,
        sample_step=SAMPLE_STEP,
        flip_legend=FLIP_LEGEND,
    )
