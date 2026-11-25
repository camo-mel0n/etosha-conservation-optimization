import os
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.ops import unary_union

# -------------------------------------------------------------------
# Files
# -------------------------------------------------------------------
VORONOI_GEOJSON = "data/geospatial/etosha_voronoi.geojson"
MGMT_GEOJSON = "data/geospatial/etosha_management_cells.geojson"
OUT_CSV = "data/processed/tourism_score_by_cell.csv"

# -------------------------------------------------------------------
# Camp coordinates
# -------------------------------------------------------------------
CAMP_COORDS = {
    "Okaukuejo": (5547, 3126),
    "Halali": (7372, 2644),
    "Namutoni": (9070, 1808),
    "Olifantsrus": (1712, 2340),
    "Onkoshi": (8310, 1292),
    "Dolomite": (596, 2475),
}

# -------------------------------------------------------------------
# Proxy tourism weights
# -------------------------------------------------------------------
CAMP_WEIGHTS = {
    "Okaukuejo": 1.00,
    "Halali": 0.72,
    "Namutoni": 0.40,
    "Dolomite": 0.33,
    "Onkoshi": 0.12,
    "Olifantsrus": 0.10,
}

# -------------------------------------------------------------------
# Settings
# -------------------------------------------------------------------
DECAY_SCALE = 1200.0
DECAY_POWER = 1.5
EXPECTED_TOTAL_CELLS = 177

RING_CODE_MAP = {
    "0-180": "R1",
    "180-360": "R2",
    "360-650": "R3",
    "outer_residual": "OR",
}

RING_SORT_ORDER = {
    "R1": 1,
    "R2": 2,
    "R3": 3,
    "OR": 4,
}


def require_file(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing required file: {path}")


def minmax_scale(series):
    s = pd.Series(series, dtype=float).replace([np.inf, -np.inf], np.nan)
    smin = s.min()
    smax = s.max()
    if pd.isna(smin) or pd.isna(smax) or abs(smax - smin) < 1e-12:
        return pd.Series(np.zeros(len(s)), index=s.index)
    return (s - smin) / (smax - smin)


def distance_decay(distance, scale=DECAY_SCALE, power=DECAY_POWER):
    return 1.0 / (1.0 + (distance / scale) ** power)


def load_layers():
    require_file(VORONOI_GEOJSON)
    require_file(MGMT_GEOJSON)

    voronoi = gpd.read_file(VORONOI_GEOJSON).set_crs(None, allow_override=True)
    mgmt = gpd.read_file(MGMT_GEOJSON).set_crs(None, allow_override=True)

    return voronoi, mgmt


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


def order_and_label_cells(cells):
    cells = cells.copy()

    cells["waterhole_id"] = pd.to_numeric(
        cells["waterhole_id"], errors="coerce"
    ).astype(int)
    cells["ring_code"] = cells["ring_label"].map(RING_CODE_MAP).fillna("UNK")
    cells["ring_sort"] = cells["ring_code"].map(RING_SORT_ORDER).fillna(99)

    cells = cells.sort_values(
        by=["waterhole_id", "ring_sort"],
        ascending=[True, True],
        kind="mergesort",
    ).reset_index(drop=True)

    cells["cell_id"] = np.arange(1, len(cells) + 1)
    cells["wh_cell_order"] = cells.groupby("waterhole_id").cumcount() + 1
    cells["cell_label"] = (
        cells["waterhole_id"].astype(str) + "_" + cells["wh_cell_order"].astype(str)
    )
    cells["zone_id"] = (
        "WH"
        + cells["waterhole_id"].astype(str)
        + "_"
        + cells["wh_cell_order"].astype(str)
    )

    return cells


def validate_cells(cells):
    total_cells = len(cells)
    print(f"Detected {total_cells} cells")

    if total_cells != EXPECTED_TOTAL_CELLS:
        raise ValueError(
            f"Expected exactly {EXPECTED_TOTAL_CELLS} cells, but found {total_cells}."
        )

    for wh_id, grp in cells.groupby("waterhole_id", sort=True):
        ring_codes = grp["ring_code"].tolist()
        ring_sorts = [RING_SORT_ORDER.get(rc, 99) for rc in ring_codes]

        if ring_sorts != sorted(ring_sorts):
            raise ValueError(
                f"Waterhole {wh_id} is not ordered correctly. Found: {ring_codes}"
            )

    print("Cell validation passed.")


def compute_cell_centers(cells):
    cells = cells.copy()
    cells["centroid"] = cells.geometry.centroid
    cells["cx"] = cells["centroid"].x
    cells["cy"] = cells["centroid"].y
    return cells


def compute_tourism_scores(cells):
    cells = cells.copy()

    for camp, (camp_x, camp_y) in CAMP_COORDS.items():
        dx = cells["cx"] - camp_x
        dy = cells["cy"] - camp_y
        dist = np.sqrt(dx**2 + dy**2)

        camp_key = camp.lower()
        cells[f"d_{camp_key}"] = dist
        cells[f"tour_{camp_key}"] = CAMP_WEIGHTS[camp] * distance_decay(dist)

    contribution_cols = [f"tour_{camp.lower()}" for camp in CAMP_COORDS.keys()]
    cells["tourism_raw"] = cells[contribution_cols].sum(axis=1)
    cells["tourism_score"] = minmax_scale(cells["tourism_raw"])

    return cells


def save_output(cells):
    out = cells.copy()

    drop_cols = ["geometry", "centroid", "ring_sort"]
    for col in drop_cols:
        if col in out.columns:
            out = out.drop(columns=[col])

    preferred_order = [
        "cell_id",
        "cell_label",
        "wh_cell_order",
        "zone_id",
        "waterhole_id",
        "waterhole_name",
        "ring_label",
        "ring_code",
        "cx",
        "cy",
        "tourism_raw",
        "tourism_score",
        "d_okaukuejo",
        "d_halali",
        "d_namutoni",
        "d_olifantsrus",
        "d_onkoshi",
        "d_dolomite",
        "tour_okaukuejo",
        "tour_halali",
        "tour_namutoni",
        "tour_olifantsrus",
        "tour_onkoshi",
        "tour_dolomite",
    ]

    existing_cols = [c for c in preferred_order if c in out.columns]
    remaining_cols = [c for c in out.columns if c not in existing_cols]
    out = out[existing_cols + remaining_cols]

    out.to_csv(OUT_CSV, index=False)
    print(f"Saved {OUT_CSV}")


def main():
    print("Loading layers...")
    voronoi, mgmt = load_layers()

    print("Adding outer residual cells...")
    all_cells = add_outer_residual_cells(voronoi, mgmt)

    print("Ordering and labeling cells...")
    all_cells = order_and_label_cells(all_cells)

    print("Validating 177-cell structure...")
    validate_cells(all_cells)

    print("Computing cell centroids...")
    all_cells = compute_cell_centers(all_cells)

    print("Computing tourism scores...")
    all_cells = compute_tourism_scores(all_cells)

    print("Saving output...")
    save_output(all_cells)

    print("\nDone ✅")


if __name__ == "__main__":
    main()
