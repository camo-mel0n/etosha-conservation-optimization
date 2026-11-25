# import os
# import numpy as np
# import pandas as pd
# import geopandas as gpd
# import matplotlib.pyplot as plt
# from matplotlib.colors import LinearSegmentedColormap
# from mpl_toolkits.axes_grid1 import make_axes_locatable

# from shapely.ops import unary_union

# BOUNDARY_GEOJSON = "etosha_boundary.geojson"
# WATERHOLES_GEOJSON = "etosha_waterholes.geojson"
# ROADS_GEOJSON = "etosha_roads.geojson"
# VORONOI_GEOJSON = "etosha_voronoi.geojson"
# MGMT_GEOJSON = "etosha_management_cells.geojson"

# # Input CSV
# CELL_SCORES_CSV = "cell_scores.csv"

# # Output files
# PRIORITY_MAP_PNG = "priority_map.png"
# PROTECTION_MAP_PNG = "protection_map.png"
# OUTPUT_SCORES_CSV = "cell_scores_with_maps.csv"

# PLOT_PRIORITY_MAP = True
# PLOT_PROTECTION_MAP = True

# # Aesthetic colors
# PARK_FILL = "#f5f1e6"
# ROAD_COLOR = "#c49a3a"

# # Better-looking map palettes
# PROTECTION_CMAP = LinearSegmentedColormap.from_list(
#     "protection_map_clean",
#     [
#         "#e8f1f2",  # very light (low)
#         "#b6d4d8",
#         "#7fb3c5",
#         "#4f8fa3",
#         "#1f5c74",  # high protection
#     ],
# )

# PRIORITY_CMAP = LinearSegmentedColormap.from_list(
#     "priority_map_clean",
#     [
#         "#fff4cc",  # low priority (safe)
#         "#ffd27f",
#         "#ff9e4a",
#         "#e65c2c",
#         "#b22222",  # high priority (danger)
#     ],
# )

# RING_CODE_MAP = {
#     "0-180": "R1",
#     "180-360": "R2",
#     "360-650": "R3",
#     "outer_residual": "OR",
# }

# # Formula exponents
# PROTECTION_A = 1.0
# PROTECTION_B = 1.0
# PRIORITY_C = 1.0
# PRIORITY_D = 1.0


# def require_file(path):
#     if not os.path.exists(path):
#         raise FileNotFoundError(f"Missing required file: {path}")


# def clamp01(x):
#     return np.clip(x, 0.0, 1.0)


# def load_layers():
#     require_file(BOUNDARY_GEOJSON)
#     require_file(WATERHOLES_GEOJSON)
#     require_file(VORONOI_GEOJSON)
#     require_file(MGMT_GEOJSON)

#     boundary = gpd.read_file(BOUNDARY_GEOJSON).set_crs(None, allow_override=True)
#     waterholes = gpd.read_file(WATERHOLES_GEOJSON).set_crs(None, allow_override=True)
#     voronoi = gpd.read_file(VORONOI_GEOJSON).set_crs(None, allow_override=True)
#     mgmt = gpd.read_file(MGMT_GEOJSON).set_crs(None, allow_override=True)

#     roads = None
#     if os.path.exists(ROADS_GEOJSON):
#         roads = gpd.read_file(ROADS_GEOJSON).set_crs(None, allow_override=True)

#     return boundary, waterholes, roads, voronoi, mgmt


# def add_outer_residual_cells(voronoi, mgmt):
#     rows = []

#     for _, vrow in voronoi.iterrows():
#         wh_id = vrow["waterhole_id"]
#         wh_name = vrow["waterhole_name"]
#         vgeom = vrow.geometry

#         same = mgmt[mgmt["waterhole_id"] == wh_id]

#         if len(same) == 0:
#             residual = vgeom
#         else:
#             used_union = unary_union(list(same.geometry))
#             residual = vgeom.difference(used_union)

#         if not residual.is_empty and residual.area > 1e-9:
#             rows.append(
#                 {
#                     "waterhole_id": wh_id,
#                     "waterhole_name": wh_name,
#                     "ring_label": "outer_residual",
#                     "geometry": residual,
#                 }
#             )

#     if rows:
#         residual_gdf = gpd.GeoDataFrame(rows, geometry="geometry", crs=voronoi.crs)
#         all_cells = pd.concat([mgmt, residual_gdf], ignore_index=True)
#         all_cells = gpd.GeoDataFrame(all_cells, geometry="geometry", crs=voronoi.crs)
#     else:
#         all_cells = mgmt.copy()

#     return all_cells


# def assign_cell_ids(all_cells):
#     all_cells = all_cells.copy()
#     all_cells["cell_id"] = np.arange(1, len(all_cells) + 1)
#     all_cells["ring_code"] = all_cells["ring_label"].map(RING_CODE_MAP).fillna("UNK")
#     all_cells["zone_id"] = (
#         "WH" + all_cells["waterhole_id"].astype(str) + "_" + all_cells["ring_code"]
#     )

#     ring_to_suffix = {"R1": "1", "R2": "2", "R3": "3", "OR": "4"}
#     all_cells["CELL_ID"] = (
#         all_cells["waterhole_id"].astype(str)
#         + "_"
#         + all_cells["ring_code"].map(ring_to_suffix).fillna(all_cells["ring_code"])
#     )
#     return all_cells


# def attach_cell_scores(cells):
#     require_file(CELL_SCORES_CSV)

#     df = pd.read_csv(CELL_SCORES_CSV, sep=None, engine="python")
#     df.columns = [str(c).strip() for c in df.columns]

#     required_cols = ["CELL_ID", "C_i_norm", "R_i_norm", "W_i"]
#     missing_cols = [c for c in required_cols if c not in df.columns]
#     if missing_cols:
#         raise ValueError(
#             f"Missing required columns in {CELL_SCORES_CSV}: {missing_cols}"
#         )

#     df = df[required_cols].copy()
#     df["CELL_ID"] = df["CELL_ID"].astype(str).str.strip()

#     for col in ["C_i_norm", "R_i_norm", "W_i"]:
#         df[col] = pd.to_numeric(df[col], errors="coerce")

#     df = df.dropna(subset=["CELL_ID"])
#     df = df.drop_duplicates(subset=["CELL_ID"], keep="first")

#     cells = cells.copy()
#     cells = cells.merge(df, on="CELL_ID", how="left")

#     # Fill missing rows intelligently:
#     # first use same-waterhole averages, then global medians
#     missing_mask = cells[["C_i_norm", "R_i_norm", "W_i"]].isna().any(axis=1)
#     if missing_mask.any():
#         global_medians = {
#             "C_i_norm": float(df["C_i_norm"].median()),
#             "R_i_norm": float(df["R_i_norm"].median()),
#             "W_i": float(df["W_i"].median()),
#         }

#         missing_ids = cells.loc[missing_mask, "CELL_ID"].tolist()
#         print(
#             "Warning: missing score rows in cell_scores.csv; filling from same-waterhole averages where possible:",
#             missing_ids,
#         )

#         for idx in cells.index[missing_mask]:
#             cell_id = str(cells.at[idx, "CELL_ID"]).strip()
#             waterhole_prefix = cell_id.split("_")[0] + "_"
#             same_wh = df[df["CELL_ID"].astype(str).str.startswith(waterhole_prefix)]

#             for col in ["C_i_norm", "R_i_norm", "W_i"]:
#                 if pd.isna(cells.at[idx, col]):
#                     if len(same_wh) > 0 and same_wh[col].notna().any():
#                         cells.at[idx, col] = float(same_wh[col].mean())
#                     else:
#                         cells.at[idx, col] = global_medians[col]

#     cells["C_i_norm"] = clamp01(cells["C_i_norm"])
#     cells["R_i_norm"] = clamp01(cells["R_i_norm"])
#     cells["W_i"] = clamp01(cells["W_i"])

#     # Section 4.2 formulas:
#     # P_i = C_i^a * (1 - R_i)^b
#     # Pr_i = W_i^c * (1 - P_i)^d
#     cells["Protection"] = (cells["C_i_norm"] ** PROTECTION_A) * (
#         (1.0 - cells["R_i_norm"]) ** PROTECTION_B
#     )
#     cells["Protection"] = clamp01(cells["Protection"])

#     cells["Priority_i"] = (cells["W_i"] ** PRIORITY_C) * (
#         (1.0 - cells["Protection"]) ** PRIORITY_D
#     )
#     cells["Priority_i"] = clamp01(cells["Priority_i"])

#     extra_csv_ids = sorted(set(df["CELL_ID"]) - set(cells["CELL_ID"]))
#     if extra_csv_ids:
#         print(
#             "Note: these cell_scores.csv rows were not used because they do not exist in generated cells:",
#             extra_csv_ids,
#         )

#     return cells


# def save_output_scores(cells):
#     out = cells.copy()
#     if "geometry" in out.columns:
#         out = out.drop(columns=["geometry"])
#     out.to_csv(OUTPUT_SCORES_CSV, index=False)
#     print(f"Saved {OUTPUT_SCORES_CSV}")


# def plot_map(boundary, roads, cells, value_col, title, cmap, out_png):
#     fig, ax = plt.subplots(figsize=(16, 8))
#     fig.patch.set_facecolor("white")
#     ax.set_facecolor("white")

#     plot_cells = cells.copy()
#     display_col = f"{value_col}_display"
#     vals = plot_cells[value_col].astype(float)

#     vmin = vals.min()
#     vmax = vals.max()
#     if abs(vmax - vmin) < 1e-12:
#         plot_cells[display_col] = 0.0
#     else:
#         plot_cells[display_col] = (vals - vmin) / (vmax - vmin)

#     boundary.plot(
#         ax=ax,
#         facecolor=PARK_FILL,
#         edgecolor="black",
#         linewidth=1.8,
#         zorder=1,
#         aspect=None,
#     )

#     divider = make_axes_locatable(ax)
#     cax = divider.append_axes("right", size="3.2%", pad=0.08)

#     plot_cells.plot(
#         ax=ax,
#         column=display_col,
#         cmap=cmap,
#         linewidth=0.28,
#         edgecolor="#4a4a4a",
#         alpha=0.94,
#         legend=True,
#         cax=cax,
#         zorder=3,
#         aspect=None,
#     )

#     if roads is not None and len(roads) > 0:
#         roads.plot(
#             ax=ax,
#             color=ROAD_COLOR,
#             linewidth=1.8,
#             alpha=0.55,
#             zorder=4,
#             aspect=None,
#         )

#     ax.set_title(title, fontsize=15)
#     ax.set_aspect("equal")
#     ax.invert_yaxis()

#     minx, miny, maxx, maxy = boundary.total_bounds
#     pad_x = 0.03 * (maxx - minx)
#     pad_y = 0.03 * (maxy - miny)
#     ax.set_xlim(minx - pad_x, maxx + pad_x)
#     ax.set_ylim(maxy + pad_y, miny - pad_y)

#     ax.set_xticks([])
#     ax.set_yticks([])
#     ax.set_xlabel("")
#     ax.set_ylabel("")

#     plt.tight_layout()
#     plt.savefig(out_png, dpi=300, bbox_inches="tight", facecolor="white")
#     plt.show()
#     print(f"Saved {out_png}")


# def main():
#     print("Loading layers...")
#     boundary, waterholes, roads, voronoi, mgmt = load_layers()

#     print("Adding outer residual cells...")
#     all_cells = add_outer_residual_cells(voronoi, mgmt)

#     print("Assigning cell IDs...")
#     all_cells = assign_cell_ids(all_cells)

#     print("Attaching cell_scores.csv and applying new formulas...")
#     all_cells = attach_cell_scores(all_cells)

#     print("Saving output scores...")
#     save_output_scores(all_cells)

#     if PLOT_PROTECTION_MAP:
#         print("Plotting protection map...")
#         plot_map(
#             boundary,
#             roads,
#             all_cells,
#             value_col="Protection",
#             title="Etosha Protection Map",
#             cmap=PROTECTION_CMAP,
#             out_png=PROTECTION_MAP_PNG,
#         )

#     if PLOT_PRIORITY_MAP:
#         print("Plotting priority map...")
#         plot_map(
#             boundary,
#             roads,
#             all_cells,
#             value_col="Priority_i",
#             title="Etosha Resource Allocation Priority Map",
#             cmap=PRIORITY_CMAP,
#             out_png=PRIORITY_MAP_PNG,
#         )

#     print("\\nDone ✅")
#     print("Key outputs:")
#     print(f"- {OUTPUT_SCORES_CSV}")
#     if PLOT_PROTECTION_MAP:
#         print(f"- {PROTECTION_MAP_PNG}")
#     if PLOT_PRIORITY_MAP:
#         print(f"- {PRIORITY_MAP_PNG}")


# if __name__ == "__main__":
#     main()
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from mpl_toolkits.axes_grid1 import make_axes_locatable

from shapely.ops import unary_union

BOUNDARY_GEOJSON = "etosha_boundary.geojson"
WATERHOLES_GEOJSON = "etosha_waterholes.geojson"
ROADS_GEOJSON = "etosha_roads.geojson"
VORONOI_GEOJSON = "etosha_voronoi.geojson"
MGMT_GEOJSON = "etosha_management_cells.geojson"

# Input CSV
CELL_SCORES_CSV = "cell_scores.csv"

# Output files
PRIORITY_MAP_PNG = "priority_map.png"
PROTECTION_MAP_PNG = "protection_map.png"
OUTPUT_SCORES_CSV = "cell_scores_with_maps.csv"

PLOT_PRIORITY_MAP = True
PLOT_PROTECTION_MAP = True

# Aesthetic colors
PARK_FILL = "#f7f7f4"

# Map-specific road colors
PROTECTION_ROAD_COLOR = "#6f8f99"  # muted blue-gray
PRIORITY_ROAD_COLOR = "#b07a52"  # muted clay

# Better-looking map palettes
PROTECTION_CMAP = LinearSegmentedColormap.from_list(
    "protection_map_clean",
    [
        "#e8f1f2",  # very light (low)
        "#b6d4d8",
        "#7fb3c5",
        "#4f8fa3",
        "#1f5c74",  # high protection
    ],
)

PRIORITY_CMAP = LinearSegmentedColormap.from_list(
    "priority_map_clean",
    [
        "#fff4cc",  # low priority
        "#ffd27f",
        "#ff9e4a",
        "#e65c2c",
        "#b22222",  # high priority
    ],
)

RING_CODE_MAP = {
    "0-180": "R1",
    "180-360": "R2",
    "360-650": "R3",
    "outer_residual": "OR",
}

# Formula exponents
PROTECTION_A = 1.0
PROTECTION_B = 1.0
PRIORITY_C = 1.0
PRIORITY_D = 1.0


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

    # Fill missing rows intelligently:
    # first use same-waterhole averages, then global medians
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

    cells["C_i_norm"] = clamp01(cells["C_i_norm"])
    cells["R_i_norm"] = clamp01(cells["R_i_norm"])
    cells["W_i"] = clamp01(cells["W_i"])

    # Section 4.2 formulas:
    # P_i = C_i^a * (1 - R_i)^b
    # Pr_i = W_i^c * (1 - P_i)^d
    cells["Protection"] = (cells["C_i_norm"] ** PROTECTION_A) * (
        (1.0 - cells["R_i_norm"]) ** PROTECTION_B
    )
    cells["Protection"] = clamp01(cells["Protection"])

    cells["Priority_i"] = (cells["W_i"] ** PRIORITY_C) * (
        (1.0 - cells["Protection"]) ** PRIORITY_D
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
    out = cells.copy()
    if "geometry" in out.columns:
        out = out.drop(columns=["geometry"])
    out.to_csv(OUTPUT_SCORES_CSV, index=False)
    print(f"Saved {OUTPUT_SCORES_CSV}")


def plot_map(boundary, roads, cells, value_col, title, cmap, out_png, road_color):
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
            color=road_color,
            linewidth=1.4,
            alpha=0.38,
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
    plt.savefig(out_png, dpi=300, bbox_inches="tight", facecolor="white")
    plt.show()
    print(f"Saved {out_png}")


def main():
    print("Loading layers...")
    boundary, waterholes, roads, voronoi, mgmt = load_layers()

    print("Adding outer residual cells...")
    all_cells = add_outer_residual_cells(voronoi, mgmt)

    print("Assigning cell IDs...")
    all_cells = assign_cell_ids(all_cells)

    print("Attaching cell_scores.csv and applying new formulas...")
    all_cells = attach_cell_scores(all_cells)

    print("Saving output scores...")
    save_output_scores(all_cells)

    if PLOT_PROTECTION_MAP:
        print("Plotting protection map...")
        plot_map(
            boundary,
            roads,
            all_cells,
            value_col="Protection",
            title="Etosha Protection Map",
            cmap=PROTECTION_CMAP,
            out_png=PROTECTION_MAP_PNG,
            road_color=PROTECTION_ROAD_COLOR,
        )

    if PLOT_PRIORITY_MAP:
        print("Plotting priority map...")
        plot_map(
            boundary,
            roads,
            all_cells,
            value_col="Priority_i",
            title="Etosha Resource Allocation Priority Map",
            cmap=PRIORITY_CMAP,
            out_png=PRIORITY_MAP_PNG,
            road_color=PRIORITY_ROAD_COLOR,
        )

    print("\nDone ✅")
    print("Key outputs:")
    print(f"- {OUTPUT_SCORES_CSV}")
    if PLOT_PROTECTION_MAP:
        print(f"- {PROTECTION_MAP_PNG}")
    if PLOT_PRIORITY_MAP:
        print(f"- {PRIORITY_MAP_PNG}")


if __name__ == "__main__":
    main()
