import os
import math
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from mpl_toolkits.axes_grid1 import make_axes_locatable
from shapely.ops import unary_union

BOUNDARY_GEOJSON = "data/geospatial/etosha_boundary.geojson"
WATERHOLES_GEOJSON = "data/geospatial/etosha_waterholes.geojson"
ROADS_GEOJSON = "data/geospatial/etosha_roads.geojson"
VORONOI_GEOJSON = "data/geospatial/etosha_voronoi.geojson"
MGMT_GEOJSON = "data/geospatial/etosha_management_cells.geojson"

# NEW baseline CSV structure:
# cell_id, lambda_i, C_i, 1 - Risk, W_i, protection_i, priority_i
CELL_SCORES_CSV = "results/baseline/cell_scores_final.csv"

# Keep this only if you still want sensitivity cases later.
# If you do not have the old sensitivity file anymore, set these to False below.
SENSITIVITY_CSV = "results/sensitivity/sensitivity_cases_exact.csv"

SHOW_BASELINE = True
SHOW_PLUS_20 = True
SHOW_MINUS_20 = True
SHOW_PLUS_50 = True
SHOW_MINUS_50 = True

OUTPUT_FOLDER = "sensitivity_map_pngs"
COMBINED_PNG = "figures/sensitivity/all_sensitivity_maps.png"

PARK_FILL = "#f7f3ea"
ROAD_COLOR = "#a68c5b"

PROTECTION_CMAP = LinearSegmentedColormap.from_list(
    "strong_brown",
    [
        "#ffffff",
        "#f0e0c5",
        "#d2b48c",
        "#a67c52",
        "#6b4f2a",
        "#3e2a14",
    ],
)

PRIORITY_CMAP = PROTECTION_CMAP

RING_CODE_MAP = {
    "0-180": "R1",
    "180-360": "R2",
    "360-650": "R3",
    "outer_residual": "OR",
}


def require_file(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing required file: {path}")


def clamp01(x):
    return np.clip(x, 0.0, 1.0)


def slugify(name):
    return (
        name.lower()
        .replace("%", "pct")
        .replace("+", "plus_")
        .replace("-", "minus_")
        .replace(" ", "_")
        .replace("__", "_")
        .replace("(", "")
        .replace(")", "")
    )


def load_layers():
    require_file(BOUNDARY_GEOJSON)
    require_file(WATERHOLES_GEOJSON)
    require_file(VORONOI_GEOJSON)
    require_file(MGMT_GEOJSON)

    boundary = gpd.read_file(BOUNDARY_GEOJSON).set_crs(None, allow_override=True)
    waterholes = gpd.read_file(WATERHOLES_GEOJSON).set_crs(None, allow_override=True)
    voronoi = gpd.read_file(VORONOI_GEOJSON).set_crs(None, allow_override=True)
    mgmt = gpd.read_file(MGMT_GEOJSON).set_crs(None, allow_override=True)

    roads = None
    if os.path.exists(ROADS_GEOJSON):
        roads = gpd.read_file(ROADS_GEOJSON).set_crs(None, allow_override=True)

    return boundary, waterholes, roads, voronoi, mgmt


def add_outer_residual_cells(voronoi, mgmt):
    rows = []

    for _, vrow in voronoi.iterrows():
        wh_id = vrow["waterhole_id"]
        wh_name = vrow["waterhole_name"]
        vgeom = vrow.geometry

        same = mgmt[mgmt["waterhole_id"] == wh_id]

        if len(same) == 0:
            residual = vgeom
        else:
            used_union = unary_union(list(same.geometry))
            residual = vgeom.difference(used_union)

        if not residual.is_empty and residual.area > 1e-9:
            rows.append(
                {
                    "waterhole_id": wh_id,
                    "waterhole_name": wh_name,
                    "ring_label": "outer_residual",
                    "geometry": residual,
                }
            )

    if rows:
        residual_gdf = gpd.GeoDataFrame(rows, geometry="geometry", crs=voronoi.crs)
        all_cells = pd.concat([mgmt, residual_gdf], ignore_index=True)
        all_cells = gpd.GeoDataFrame(all_cells, geometry="geometry", crs=voronoi.crs)
    else:
        all_cells = mgmt.copy()

    return all_cells


def assign_cell_ids(all_cells):
    all_cells = all_cells.copy()
    all_cells["cell_id_internal"] = np.arange(1, len(all_cells) + 1)
    all_cells["ring_code"] = all_cells["ring_label"].map(RING_CODE_MAP).fillna("UNK")
    all_cells["zone_id"] = (
        "WH" + all_cells["waterhole_id"].astype(str) + "_" + all_cells["ring_code"]
    )

    ring_to_suffix = {"R1": "1", "R2": "2", "R3": "3", "OR": "4"}
    all_cells["CELL_ID"] = (
        all_cells["waterhole_id"].astype(str)
        + "_"
        + all_cells["ring_code"].map(ring_to_suffix).fillna(all_cells["ring_code"])
    )
    return all_cells


def attach_baseline_scores(cells):
    require_file(CELL_SCORES_CSV)

    df = pd.read_csv(CELL_SCORES_CSV, sep=None, engine="python", encoding="utf-8-sig")
    df.columns = [str(c).replace("\ufeff", "").strip() for c in df.columns]

    # New structure uses lowercase cell_id
    if "cell_id" not in df.columns:
        raise ValueError(
            f"Could not find 'cell_id' in {CELL_SCORES_CSV}. Parsed columns were: {list(df.columns)}"
        )

    required_cols = ["cell_id", "protection_i", "priority_i"]
    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        raise ValueError(
            f"Missing required columns in {CELL_SCORES_CSV}: {missing_cols}"
        )

    df = df[required_cols].copy()
    df["cell_id"] = df["cell_id"].astype(str).str.strip()
    df["protection_i"] = pd.to_numeric(df["protection_i"], errors="coerce")
    df["priority_i"] = pd.to_numeric(df["priority_i"], errors="coerce")

    df = df.dropna(subset=["cell_id"])
    df = df.drop_duplicates(subset=["cell_id"], keep="first")

    cells = cells.copy()
    cells = cells.merge(df, left_on="CELL_ID", right_on="cell_id", how="left")

    global_protection = float(df["protection_i"].median())
    global_priority = float(df["priority_i"].median())

    missing_mask = cells[["protection_i", "priority_i"]].isna().any(axis=1)
    if missing_mask.any():
        for idx in cells.index[missing_mask]:
            cell_id = str(cells.at[idx, "CELL_ID"]).strip()
            waterhole_prefix = cell_id.split("_")[0] + "_"
            same_wh = df[df["cell_id"].astype(str).str.startswith(waterhole_prefix)]

            if pd.isna(cells.at[idx, "protection_i"]):
                if len(same_wh) > 0 and same_wh["protection_i"].notna().any():
                    cells.at[idx, "protection_i"] = float(
                        same_wh["protection_i"].mean()
                    )
                else:
                    cells.at[idx, "protection_i"] = global_protection

            if pd.isna(cells.at[idx, "priority_i"]):
                if len(same_wh) > 0 and same_wh["priority_i"].notna().any():
                    cells.at[idx, "priority_i"] = float(same_wh["priority_i"].mean())
                else:
                    cells.at[idx, "priority_i"] = global_priority

    cells["Protection"] = clamp01(cells["protection_i"])
    cells["Priority_i"] = clamp01(cells["priority_i"])

    return cells[["CELL_ID", "Protection", "Priority_i"]].copy()


def load_sensitivity_cases():
    require_file(SENSITIVITY_CSV)

    df = pd.read_csv(SENSITIVITY_CSV, sep=None, engine="python", encoding="utf-8-sig")
    df.columns = [str(c).replace("\ufeff", "").strip() for c in df.columns]

    if "CELL_ID" not in df.columns:
        raise ValueError(
            f"Could not find CELL_ID in {SENSITIVITY_CSV}. Parsed columns were: {list(df.columns)}"
        )

    df["CELL_ID"] = df["CELL_ID"].astype(str).str.strip()

    cases = {
        "+20%": df[["CELL_ID", "protection_+20%", "priority_+20%"]].rename(
            columns={"protection_+20%": "Protection", "priority_+20%": "Priority_i"}
        ),
        "-20%": df[["CELL_ID", "protection_-_20%", "priority_-_20%"]].rename(
            columns={"protection_-_20%": "Protection", "priority_-_20%": "Priority_i"}
        ),
        "+50%": df[["CELL_ID", "protection_+50%", "priority_+50%"]].rename(
            columns={"protection_+50%": "Protection", "priority_+50%": "Priority_i"}
        ),
        "-50%": df[["CELL_ID", "protection_-50%", "priority_-50%"]].rename(
            columns={"protection_-50%": "Protection", "priority_-50%": "Priority_i"}
        ),
    }

    for name, case_df in cases.items():
        case_df["Protection"] = pd.to_numeric(case_df["Protection"], errors="coerce")
        case_df["Priority_i"] = pd.to_numeric(case_df["Priority_i"], errors="coerce")
        case_df["Protection"] = clamp01(case_df["Protection"])
        case_df["Priority_i"] = clamp01(case_df["Priority_i"])
        cases[name] = case_df.drop_duplicates(subset=["CELL_ID"], keep="first")

    return cases


def merge_case_into_cells(base_cells, case_df):
    out = base_cells.copy()
    out = out.merge(case_df, on="CELL_ID", how="left")
    return out


def plot_map(
    boundary, roads, cells, value_col, title, cmap, out_path=None, show_plot=True
):
    fig, ax = plt.subplots(figsize=(16, 8))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    plot_cells = cells.copy()
    display_col = f"{value_col}_display"
    vals = plot_cells[value_col].astype(float)

    vmin = vals.min()
    vmax = vals.max()
    if abs(vmax - vmin) < 1e-12:
        plot_cells[display_col] = 0.0
    else:
        plot_cells[display_col] = (vals - vmin) / (vmax - vmin)

    boundary.plot(
        ax=ax,
        facecolor=PARK_FILL,
        edgecolor="black",
        linewidth=1.8,
        zorder=1,
        aspect=None,
    )

    divider = make_axes_locatable(ax)
    cax = divider.append_axes("right", size="3.2%", pad=0.08)

    plot_cells.plot(
        ax=ax,
        column=display_col,
        cmap=cmap,
        linewidth=0.30,
        edgecolor="#2b2b2b",
        alpha=0.98,
        legend=True,
        cax=cax,
        zorder=3,
        aspect=None,
    )

    if roads is not None and len(roads) > 0:
        roads.plot(
            ax=ax,
            color=ROAD_COLOR,
            linewidth=1.8,
            alpha=0.60,
            zorder=4,
            aspect=None,
        )

    ax.set_title(title, fontsize=15)
    ax.set_aspect("equal")
    ax.invert_yaxis()

    minx, miny, maxx, maxy = boundary.total_bounds
    pad_x = 0.03 * (maxx - minx)
    pad_y = 0.03 * (maxy - miny)
    ax.set_xlim(minx - pad_x, maxx + pad_x)
    ax.set_ylim(maxy + pad_y, miny - pad_y)

    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlabel("")
    ax.set_ylabel("")

    plt.tight_layout()

    if out_path is not None:
        plt.savefig(out_path, dpi=300, bbox_inches="tight", facecolor="white")

    if show_plot:
        plt.show()
    else:
        plt.close(fig)


def show_and_save_case(boundary, roads, base_cells, name, case_df):
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    cells = merge_case_into_cells(base_cells, case_df)
    print(f"\nShowing {name} maps...")

    base_slug = slugify(name)

    protection_path = os.path.join(OUTPUT_FOLDER, f"{base_slug}_protection.png")
    priority_path = os.path.join(OUTPUT_FOLDER, f"{base_slug}_priority.png")

    plot_map(
        boundary,
        roads,
        cells,
        value_col="Protection",
        title=f"Etosha Protection Map ({name})",
        cmap=PROTECTION_CMAP,
        out_path=protection_path,
        show_plot=True,
    )

    plot_map(
        boundary,
        roads,
        cells,
        value_col="Priority_i",
        title=f"Etosha Resource Allocation Priority Map ({name})",
        cmap=PRIORITY_CMAP,
        out_path=priority_path,
        show_plot=True,
    )

    return [protection_path, priority_path]


def build_combined_png(image_paths, output_path):
    images = [plt.imread(p) for p in image_paths if os.path.exists(p)]
    if not images:
        print("No individual PNGs found to combine.")
        return

    n = len(images)
    cols = 2
    rows = math.ceil(n / cols)

    fig, axes = plt.subplots(rows, cols, figsize=(16, 6 * rows))
    if rows == 1 and cols == 1:
        axes = np.array([[axes]])
    elif rows == 1:
        axes = np.array([axes])
    elif cols == 1:
        axes = np.array([[ax] for ax in axes])

    axes = np.array(axes).reshape(rows, cols)

    for ax in axes.flatten():
        ax.axis("off")

    for ax, img_path, img in zip(axes.flatten(), image_paths, images):
        ax.imshow(img)
        ax.set_title(os.path.basename(img_path), fontsize=11)
        ax.axis("off")

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved combined PNG: {output_path}")


def main():
    print("Loading layers...")
    boundary, waterholes, roads, voronoi, mgmt = load_layers()

    print("Adding outer residual cells...")
    all_cells = add_outer_residual_cells(voronoi, mgmt)

    print("Assigning cell IDs...")
    all_cells = assign_cell_ids(all_cells)
    base_cells = all_cells[["CELL_ID", "geometry"]].copy()
    base_cells = gpd.GeoDataFrame(base_cells, geometry="geometry", crs=all_cells.crs)

    saved_pngs = []

    if SHOW_BASELINE:
        print("Loading baseline from new cell_scores.csv structure...")
        baseline_df = attach_baseline_scores(base_cells)
        saved_pngs.extend(
            show_and_save_case(boundary, roads, base_cells, "Baseline", baseline_df)
        )

    if any([SHOW_PLUS_20, SHOW_MINUS_20, SHOW_PLUS_50, SHOW_MINUS_50]):
        sens_cases = load_sensitivity_cases()

        ordered_cases = []
        if SHOW_PLUS_20:
            ordered_cases.append(("+20%", sens_cases["+20%"]))
        if SHOW_MINUS_20:
            ordered_cases.append(("-20%", sens_cases["-20%"]))
        if SHOW_PLUS_50:
            ordered_cases.append(("+50%", sens_cases["+50%"]))
        if SHOW_MINUS_50:
            ordered_cases.append(("-50%", sens_cases["-50%"]))

        for name, case_df in ordered_cases:
            saved_pngs.extend(
                show_and_save_case(boundary, roads, base_cells, name, case_df)
            )

    build_combined_png(saved_pngs, COMBINED_PNG)

    print("\nDone ✅")
    print(f"Saved individual PNGs in folder: {OUTPUT_FOLDER}")
    print(f"Saved combined PNG: {COMBINED_PNG}")


if __name__ == "__main__":
    main()
