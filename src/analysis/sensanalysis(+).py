import os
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

# Input CSV
CELL_SCORES_CSV = "data/processed/cell_scores.csv"

# Output CSV


# Show maps only; do not save them
SHOW_PRIORITY_MAP = True
SHOW_PROTECTION_MAP = True
SAVE_MAP_IMAGES = False

# ------------------------------------------------------------
# Section 7 sensitivity analysis toggle
# Keep ONLY ONE of the three lines below uncommented.
# ------------------------------------------------------------
SENSITIVITY_COVERAGE_MULTIPLIER = 1.00  # baseline / no sensitivity change
# SENSITIVITY_COVERAGE_MULTIPLIER = 1.20  # +20% coverage sensitivity test
# SENSITIVITY_COVERAGE_MULTIPLIER = 1.50  # +50% coverage sensitivity test
OUTPUT_SCORES_CSV = (
    f"cell_scores_sensitivity_x{SENSITIVITY_COVERAGE_MULTIPLIER:.2f}.csv"
)
# ------------------------------------------------------------
# Hardcoded static-model weights from your final table
# Protection: P_i = 0.524539*C_i + 0.475461*(1 - R_i)
# Priority:   Pr_i = W_i^0.639016 * (1 - P_i)^0.360984
# ------------------------------------------------------------
PROTECTION_COVERAGE_WEIGHT = 0.524539
PROTECTION_RISKPRIME_WEIGHT = 0.475461
PRIORITY_WILDLIFE_EXPONENT = 0.639016
PRIORITY_GAP_EXPONENT = 0.360984

# Aesthetic colors
PARK_FILL = "#f5f1e6"
ROAD_COLOR = "#c49a3a"

PROTECTION_CMAP = LinearSegmentedColormap.from_list(
    "protection_map_clean",
    ["#c65a5a", "#e6c98b", "#dfe8b3", "#8fbc8f", "#2f6b3f"],
)

PRIORITY_CMAP = LinearSegmentedColormap.from_list(
    "priority_map_clean",
    ["#2f6b3f", "#8fbc8f", "#e6c98b", "#d98b5f", "#b23a48"],
)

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
    all_cells["cell_id"] = np.arange(1, len(all_cells) + 1)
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


def attach_cell_scores(cells):
    require_file(CELL_SCORES_CSV)

    df = pd.read_csv(CELL_SCORES_CSV, sep=None, engine="python")
    df.columns = [str(c).strip() for c in df.columns]

    required_cols = ["CELL_ID", "C_i_norm", "R_i_norm", "W_i"]
    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        raise ValueError(
            f"Missing required columns in {CELL_SCORES_CSV}: {missing_cols}"
        )

    df = df[required_cols].copy()
    df["CELL_ID"] = df["CELL_ID"].astype(str).str.strip()

    for col in ["C_i_norm", "R_i_norm", "W_i"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["CELL_ID"])
    df = df.drop_duplicates(subset=["CELL_ID"], keep="first")

    cells = cells.copy()
    cells = cells.merge(df, on="CELL_ID", how="left")

    # Fill missing rows using same-waterhole averages, then global medians.
    missing_mask = cells[["C_i_norm", "R_i_norm", "W_i"]].isna().any(axis=1)
    if missing_mask.any():
        global_medians = {
            "C_i_norm": float(df["C_i_norm"].median()),
            "R_i_norm": float(df["R_i_norm"].median()),
            "W_i": float(df["W_i"].median()),
        }

        missing_ids = cells.loc[missing_mask, "CELL_ID"].tolist()
        print(
            "Warning: missing score rows in cell_scores.csv; filling from same-waterhole averages where possible:",
            missing_ids,
        )

        for idx in cells.index[missing_mask]:
            cell_id = str(cells.at[idx, "CELL_ID"]).strip()
            waterhole_prefix = cell_id.split("_")[0] + "_"
            same_wh = df[df["CELL_ID"].astype(str).str.startswith(waterhole_prefix)]

            for col in ["C_i_norm", "R_i_norm", "W_i"]:
                if pd.isna(cells.at[idx, col]):
                    if len(same_wh) > 0 and same_wh[col].notna().any():
                        cells.at[idx, col] = float(same_wh[col].mean())
                    else:
                        cells.at[idx, col] = global_medians[col]

    cells["C_i_norm"] = clamp01(cells["C_i_norm"].astype(float))
    cells["R_i_norm"] = clamp01(cells["R_i_norm"].astype(float))
    cells["W_i"] = clamp01(cells["W_i"].astype(float))

    # Section 7: sensitivity only changes the coverage side.
    delta = SENSITIVITY_COVERAGE_MULTIPLIER - 1.0
    cells["C_i_sensitivity"] = cells["C_i_norm"] + delta * (1.0 - cells["C_i_norm"])
    cells["C_i_sensitivity"] = clamp01(cells["C_i_sensitivity"])

    # Protection-favorable risk term.
    cells["Risk_prime"] = clamp01(1.0 - cells["R_i_norm"])

    # Static protection model:
    # P_i = 0.524539*C_i + 0.475461*(1 - R_i)
    cells["Protection"] = (
        PROTECTION_COVERAGE_WEIGHT * cells["C_i_sensitivity"]
        + PROTECTION_RISKPRIME_WEIGHT * cells["Risk_prime"]
    )
    cells["Protection"] = clamp01(cells["Protection"])

    # Static priority model:
    # Pr_i = W_i^0.639016 * (1 - P_i)^0.360984
    cells["Priority_i"] = (cells["W_i"] ** PRIORITY_WILDLIFE_EXPONENT) * (
        (1.0 - cells["Protection"]) ** PRIORITY_GAP_EXPONENT
    )
    cells["Priority_i"] = clamp01(cells["Priority_i"])

    extra_csv_ids = sorted(set(df["CELL_ID"]) - set(cells["CELL_ID"]))
    if extra_csv_ids:
        print(
            "Note: these cell_scores.csv rows were not used because they do not exist in generated cells:",
            extra_csv_ids,
        )

    return cells


def save_output_scores(cells):
    # Output a clean analysis CSV in the same spirit as cell_scores.csv,
    # but with sensitivity-adjusted coverage and final model outputs.
    out = cells[
        [
            "CELL_ID",
            "C_i_norm",
            "R_i_norm",
            "W_i",
            "C_i_sensitivity",
            "Risk_prime",
            "Protection",
            "Priority_i",
        ]
    ].copy()

    out.insert(4, "sensitivity_multiplier", SENSITIVITY_COVERAGE_MULTIPLIER)

    out.to_csv(OUTPUT_SCORES_CSV, index=False)
    print(f"Saved {OUTPUT_SCORES_CSV}")


def plot_map(boundary, roads, cells, value_col, title, cmap):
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
        linewidth=0.28,
        edgecolor="#4a4a4a",
        alpha=0.94,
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
            alpha=0.55,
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
    plt.show()
    plt.close(fig)


def main():
    print("Using hardcoded static-model weights...")
    print(
        "Protection weights:", PROTECTION_COVERAGE_WEIGHT, PROTECTION_RISKPRIME_WEIGHT
    )
    print("Priority exponents:", PRIORITY_WILDLIFE_EXPONENT, PRIORITY_GAP_EXPONENT)
    print("Coverage sensitivity multiplier:", SENSITIVITY_COVERAGE_MULTIPLIER)

    print("Loading layers...")
    boundary, waterholes, roads, voronoi, mgmt = load_layers()

    print("Adding outer residual cells...")
    all_cells = add_outer_residual_cells(voronoi, mgmt)

    print("Assigning cell IDs...")
    all_cells = assign_cell_ids(all_cells)

    print("Attaching cell_scores.csv and applying static weighted formulas...")
    all_cells = attach_cell_scores(all_cells)

    print("Saving output CSV for sensitivity analysis...")
    save_output_scores(all_cells)

    sensitivity_suffix = (
        "Baseline"
        if abs(SENSITIVITY_COVERAGE_MULTIPLIER - 1.00) < 1e-12
        else f"Coverage x{SENSITIVITY_COVERAGE_MULTIPLIER:.2f}"
    )

    if SHOW_PROTECTION_MAP:
        print("Showing protection map...")
        plot_map(
            boundary,
            roads,
            all_cells,
            value_col="Protection",
            title=f"Etosha Protection Map ({sensitivity_suffix})",
            cmap=PROTECTION_CMAP,
        )

    if SHOW_PRIORITY_MAP:
        print("Showing priority map...")
        plot_map(
            boundary,
            roads,
            all_cells,
            value_col="Priority_i",
            title=f"Etosha Resource Allocation Priority Map ({sensitivity_suffix})",
            cmap=PRIORITY_CMAP,
        )

    print("\nDone ✅")
    print("Key output:")
    print(f"- {OUTPUT_SCORES_CSV}")
    print("- maps are displayed only and not saved")


if __name__ == "__main__":
    main()
