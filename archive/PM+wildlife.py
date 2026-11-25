import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt

from shapely.ops import unary_union

BOUNDARY_GEOJSON = "etosha_boundary.geojson"
WATERHOLES_GEOJSON = "etosha_waterholes.geojson"
ROADS_GEOJSON = "etosha_roads.geojson"
VORONOI_GEOJSON = "etosha_voronoi.geojson"
MGMT_GEOJSON = "etosha_management_cells.geojson"
WILDLIFE_COORDS_CSV = "wildlifecoords.csv"

CELL_SCORES_CSV = "management_cell_scores.csv"
WILDLIFE_ZONE_COUNTS_CSV = "wildlife_counts_by_zone.csv"
PRIORITY_MAP_PNG = "priority_map.png"
PROTECTION_MAP_PNG = "protection_map.png"

PLOT_PRIORITY_MAP = True
PLOT_PROTECTION_MAP = True

PARK_FILL = "#bdb68b"
PRIORITY_CMAP = "YlOrRd"
PROTECTION_CMAP = "YlGn"

ALPHA = {
    "WH": 0.30,
    "WD": 0.25,
    "EC": 0.20,
    "BD": 0.15,
    "SM": 0.10,
}

BETA = {
    "PO": 0.35,
    "IA": 0.30,
    "FR": 0.15,
    "HW": 0.05,
    "TR": 0.15,
}

COVERAGE_PARAMS = {
    "a": 1.20,
    "b": 0.90,
    "c": 0.70,
}

RING_SCORES = {
    "0-180": 1.00,
    "180-360": 0.70,
    "360-650": 0.40,
    "outer_residual": 0.15,
}

RING_CODE_MAP = {
    "0-180": "R1",
    "180-360": "R2",
    "360-650": "R3",
    "outer_residual": "OR",
}

FIRE_FALLBACK = 0.20
HWC_FALLBACK = 0.10


def require_file(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing required file: {path}")


def clamp01(x):
    return np.clip(x, 0.0, 1.0)


def minmax_scale(series):
    s = pd.Series(series, dtype=float).replace([np.inf, -np.inf], np.nan)
    smin = s.min()
    smax = s.max()
    if pd.isna(smin) or pd.isna(smax) or abs(smax - smin) < 1e-12:
        return pd.Series(np.zeros(len(s)), index=s.index)
    return (s - smin) / (smax - smin)


def inverse_distance_score(distances):
    raw = 1.0 / (1.0 + pd.Series(distances, dtype=float))
    return minmax_scale(raw)


def nearest_distance_to_union(point_geoms, target_union):
    return np.array([geom.distance(target_union) for geom in point_geoms], dtype=float)


def count_points_within_radius(point_geoms, target_points, radius):
    target_list = list(target_points)
    counts = []
    for geom in point_geoms:
        c = sum(1 for tp in target_list if geom.distance(tp) <= radius)
        counts.append(c)
    return np.array(counts, dtype=float)


def load_wildlife_coords(path=WILDLIFE_COORDS_CSV):
    if not os.path.exists(path):
        return None

    wildlife = pd.read_csv(path)
    required = {"name", "x", "y"}
    if not required.issubset(wildlife.columns):
        raise ValueError(f"{path} must contain columns: {sorted(required)}")

    wildlife = wildlife.copy()
    wildlife["name"] = wildlife["name"].astype(str).str.strip()
    wildlife["x"] = pd.to_numeric(wildlife["x"], errors="coerce")
    wildlife["y"] = pd.to_numeric(wildlife["y"], errors="coerce")
    wildlife = wildlife.dropna(subset=["name", "x", "y"]).reset_index(drop=True)

    return gpd.GeoDataFrame(
        wildlife,
        geometry=gpd.points_from_xy(wildlife["x"], wildlife["y"]),
        crs=None,
    )


def save_wildlife_zone_counts(cells, wildlife_gdf):
    if wildlife_gdf is None or len(wildlife_gdf) == 0:
        print(
            f"Skipped {WILDLIFE_ZONE_COUNTS_CSV} (no wildlife coordinate file found)."
        )
        return

    species_order = ["Bird", "Elephant", "Herbivore", "Predator", "Rhino", "Zebra"]

    zone_polys = cells[
        [
            "cell_id",
            "zone_id",
            "waterhole_id",
            "waterhole_name",
            "ring_label",
            "ring_code",
            "geometry",
        ]
    ].copy()
    joined = gpd.sjoin(
        wildlife_gdf[["name", "geometry"]],
        zone_polys,
        how="left",
        predicate="within",
    )

    counts = (
        joined.dropna(subset=["zone_id"])
        .groupby(["zone_id", "name"])
        .size()
        .unstack(fill_value=0)
    )

    for species in species_order:
        if species not in counts.columns:
            counts[species] = 0

    counts = counts[species_order]

    out = cells[
        [
            "cell_id",
            "zone_id",
            "waterhole_id",
            "waterhole_name",
            "ring_label",
            "ring_code",
        ]
    ].copy()
    out = out.merge(counts, left_on="zone_id", right_index=True, how="left")

    for species in species_order:
        out[species] = out[species].fillna(0).astype(int)

    out.to_csv(WILDLIFE_ZONE_COUNTS_CSV, index=False)
    print(f"Saved {WILDLIFE_ZONE_COUNTS_CSV}")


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

    return all_cells


def compute_base_features(boundary, waterholes, roads, all_cells):
    boundary_geom = boundary.geometry.iloc[0]
    boundary_edge = boundary_geom.boundary
    road_union = (
        unary_union(list(roads.geometry))
        if roads is not None and len(roads) > 0
        else None
    )

    all_cells = all_cells.copy()
    all_cells["centroid"] = all_cells.geometry.centroid
    all_cells["area_units2"] = all_cells.geometry.area

    wh_lookup = waterholes.set_index("id")["geometry"].to_dict()
    all_cells["assigned_waterhole_geom"] = all_cells["waterhole_id"].map(wh_lookup)

    centroids = list(all_cells["centroid"])

    if road_union is not None:
        all_cells["d_road"] = nearest_distance_to_union(centroids, road_union)
    else:
        all_cells["d_road"] = np.nan

    all_cells["d_waterhole"] = [
        c.distance(wh_geom)
        for c, wh_geom in zip(
            all_cells["centroid"], all_cells["assigned_waterhole_geom"]
        )
    ]

    all_cells["d_boundary"] = nearest_distance_to_union(centroids, boundary_edge)

    return all_cells


def compute_factor_scores(waterholes, roads, cells):
    cells = cells.copy()

    road_fill = cells["d_road"].max() if cells["d_road"].notna().any() else 1e6
    cells["road_score"] = inverse_distance_score(cells["d_road"].fillna(road_fill))
    cells["waterhole_score"] = inverse_distance_score(cells["d_waterhole"])
    cells["boundary_score"] = inverse_distance_score(cells["d_boundary"])

    nearby_counts = count_points_within_radius(
        list(cells["centroid"]), waterholes.geometry, radius=800.0
    )
    cells["local_wh_density"] = minmax_scale(nearby_counts)

    cells["ring_score"] = (
        cells["ring_label"].map(RING_SCORES).fillna(RING_SCORES["outer_residual"])
    )

    area_inverse = 1.0 / (1.0 + cells["area_units2"])
    cells["small_area_score"] = minmax_scale(area_inverse)

    cells["WH_i"] = cells["waterhole_score"]
    cells["WD_i"] = cells["ring_score"]
    cells["EC_i"] = clamp01(0.5 * cells["WH_i"] + 0.5 * cells["WD_i"])
    cells["BD_i"] = clamp01(
        0.7 * cells["local_wh_density"] + 0.3 * cells["small_area_score"]
    )
    cells["SM_i"] = clamp01(0.5 * cells["WH_i"] + 0.5 * cells["local_wh_density"])

    cells["PO_i"] = cells["road_score"]
    cells["IA_i"] = cells["boundary_score"]
    cells["FR_i"] = FIRE_FALLBACK
    cells["HW_i"] = HWC_FALLBACK
    cells["TR_i"] = clamp01(0.7 * cells["road_score"] + 0.3 * cells["waterhole_score"])

    cells["ACC_i"] = clamp01(
        0.65 * cells["road_score"] + 0.35 * (1.0 - cells["boundary_score"])
    )
    cells["DET_i"] = clamp01(0.55 * cells["ACC_i"] + 0.45 * cells["WH_i"])

    cells["x_i"] = clamp01(0.70 * cells["ACC_i"] + 0.30 * cells["WH_i"])
    cells["y_i"] = clamp01(0.40 * (1.0 - cells["ACC_i"]) + 0.60 * cells["DET_i"])
    cells["z_i"] = clamp01(0.50 * cells["WH_i"] + 0.50 * cells["DET_i"])

    return cells


def compute_model_scores(cells):
    cells = cells.copy()

    cells["W_i"] = (
        ALPHA["WH"] * cells["WH_i"]
        + ALPHA["WD"] * cells["WD_i"]
        + ALPHA["EC"] * cells["EC_i"]
        + ALPHA["BD"] * cells["BD_i"]
        + ALPHA["SM"] * cells["SM_i"]
    )
    cells["W_i"] = clamp01(cells["W_i"])

    cells["R_i"] = (
        BETA["PO"] * cells["PO_i"]
        + BETA["IA"] * cells["IA_i"]
        + BETA["FR"] * cells["FR_i"]
        + BETA["HW"] * cells["HW_i"]
        + BETA["TR"] * cells["TR_i"]
    )
    cells["R_i"] = clamp01(cells["R_i"])

    expo = (
        COVERAGE_PARAMS["a"] * cells["x_i"]
        + COVERAGE_PARAMS["b"] * cells["y_i"]
        + COVERAGE_PARAMS["c"] * cells["z_i"]
    )
    cells["C_i"] = 1.0 - np.exp(-expo)
    cells["C_i"] = clamp01(cells["C_i"])

    cells["P_i"] = cells["W_i"] * cells["C_i"] * (1.0 - cells["R_i"])
    cells["P_i"] = clamp01(cells["P_i"])

    cells["Priority_i"] = cells["W_i"] * cells["R_i"] * (1.0 - cells["C_i"])
    cells["Priority_i"] = clamp01(cells["Priority_i"])

    return cells


def save_scores_csv(cells):
    out = cells.copy()

    for col in ["geometry", "centroid", "assigned_waterhole_geom"]:
        if col in out.columns:
            out = out.drop(columns=[col])

    preferred_order = [
        "cell_id",
        "zone_id",
        "waterhole_id",
        "waterhole_name",
        "ring_label",
        "ring_code",
        "area_units2",
        "d_road",
        "d_waterhole",
        "d_boundary",
        "road_score",
        "waterhole_score",
        "boundary_score",
        "local_wh_density",
        "ring_score",
        "small_area_score",
        "WH_i",
        "WD_i",
        "EC_i",
        "BD_i",
        "SM_i",
        "PO_i",
        "IA_i",
        "FR_i",
        "HW_i",
        "TR_i",
        "ACC_i",
        "DET_i",
        "x_i",
        "y_i",
        "z_i",
        "W_i",
        "R_i",
        "C_i",
        "P_i",
        "Priority_i",
    ]

    existing_cols = [c for c in preferred_order if c in out.columns]
    remaining_cols = [c for c in out.columns if c not in existing_cols]
    out = out[existing_cols + remaining_cols]

    out.to_csv(CELL_SCORES_CSV, index=False)
    print(f"Saved {CELL_SCORES_CSV}")


def plot_map(boundary, cells, value_col, title, cmap, out_png):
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

    plot_cells.plot(
        ax=ax,
        column=display_col,
        cmap=cmap,
        linewidth=0.35,
        edgecolor="#333333",
        alpha=0.92,
        legend=True,
        zorder=2,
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

    plt.tight_layout()
    plt.savefig(out_png, dpi=300, bbox_inches="tight", facecolor="white")
    plt.show()
    print(f"Saved {out_png}")


def main():
    print("Loading layers...")
    boundary, waterholes, roads, voronoi, mgmt = load_layers()

    print("Loading wildlife coordinates...")
    wildlife_gdf = load_wildlife_coords()

    print("Adding outer residual cells...")
    all_cells = add_outer_residual_cells(voronoi, mgmt)

    print("Assigning cell IDs...")
    all_cells = assign_cell_ids(all_cells)

    print("Computing geometric features...")
    all_cells = compute_base_features(boundary, waterholes, roads, all_cells)

    print("Computing factor proxies...")
    all_cells = compute_factor_scores(waterholes, roads, all_cells)

    print("Applying model formulas...")
    all_cells = compute_model_scores(all_cells)

    print("Saving scores CSV...")
    save_scores_csv(all_cells)

    print("Saving wildlife counts by zone...")
    save_wildlife_zone_counts(all_cells, wildlife_gdf)

    if PLOT_PRIORITY_MAP:
        print("Plotting priority map...")
        plot_map(
            boundary,
            all_cells,
            value_col="Priority_i",
            title="Etosha Priority Map (Rescaled 0–1)",
            cmap=PRIORITY_CMAP,
            out_png=PRIORITY_MAP_PNG,
        )

    if PLOT_PROTECTION_MAP:
        print("Plotting protection map...")
        plot_map(
            boundary,
            all_cells,
            value_col="P_i",
            title="Etosha Protection Score Map (Rescaled 0–1)",
            cmap=PROTECTION_CMAP,
            out_png=PROTECTION_MAP_PNG,
        )

    print("\nDone ✅")
    print("Key outputs:")
    print(f"- {CELL_SCORES_CSV}")
    if PLOT_PRIORITY_MAP:
        print(f"- {PRIORITY_MAP_PNG}")
    if PLOT_PROTECTION_MAP:
        print(f"- {PROTECTION_MAP_PNG}")


if __name__ == "__main__":
    main()
