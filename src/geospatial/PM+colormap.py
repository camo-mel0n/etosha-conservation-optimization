import os
import numpy as np
import pandas as pd
import geopandas as gpd

from shapely.ops import unary_union

BOUNDARY_GEOJSON = "data/geospatial/etosha_boundary.geojson"
WATERHOLES_GEOJSON = "data/geospatial/etosha_waterholes.geojson"
VORONOI_GEOJSON = "data/geospatial/etosha_voronoi.geojson"
MGMT_GEOJSON = "data/geospatial/etosha_management_cells.geojson"

PIXEL_VALUES_CSV = "data/processed/moisture_map__from__moisture_legend_pixel_values.csv"

OUTPUT_CSV = "data/processed/management_cell_scores.csv"

INCLUDE_OUTER_RESIDUAL = True

RING_ORDER = {
    "0-180": 1,
    "180-360": 2,
    "360-650": 3,
    "360-800": 3,
    "outer_residual": 4,
}

# if your image y-axis is upside down relative to geojson, set this True
FLIP_Y_FOR_IMAGE_COORDS = True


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


def load_layers():
    require_file(BOUNDARY_GEOJSON)
    require_file(WATERHOLES_GEOJSON)
    require_file(VORONOI_GEOJSON)
    require_file(MGMT_GEOJSON)

    boundary = gpd.read_file(BOUNDARY_GEOJSON).set_crs(None, allow_override=True)
    waterholes = gpd.read_file(WATERHOLES_GEOJSON).set_crs(None, allow_override=True)
    voronoi = gpd.read_file(VORONOI_GEOJSON).set_crs(None, allow_override=True)
    mgmt = gpd.read_file(MGMT_GEOJSON).set_crs(None, allow_override=True)

    return boundary, waterholes, voronoi, mgmt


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


def load_pixel_value_points(path=PIXEL_VALUES_CSV, target_bounds=None):
    require_file(path)

    df = pd.read_csv(path)
    required = {"px", "py", "value"}
    if not required.issubset(df.columns):
        raise ValueError(f"{path} must contain columns: {sorted(required)}")

    df = df.copy()
    df["px"] = pd.to_numeric(df["px"], errors="coerce")
    df["py"] = pd.to_numeric(df["py"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["px", "py", "value"]).reset_index(drop=True)

    px_min = df["px"].min()
    px_max = df["px"].max()
    py_min = df["py"].min()
    py_max = df["py"].max()

    if target_bounds is None:
        x = df["px"].values
        y = df["py"].values
    else:
        minx, miny, maxx, maxy = target_bounds

        if abs(px_max - px_min) < 1e-12:
            x = np.full(len(df), (minx + maxx) / 2.0)
        else:
            x = minx + (df["px"].values - px_min) * (maxx - minx) / (px_max - px_min)

        if abs(py_max - py_min) < 1e-12:
            y = np.full(len(df), (miny + maxy) / 2.0)
        else:
            if FLIP_Y_FOR_IMAGE_COORDS:
                y = maxy - (df["py"].values - py_min) * (maxy - miny) / (
                    py_max - py_min
                )
            else:
                y = miny + (df["py"].values - py_min) * (maxy - miny) / (
                    py_max - py_min
                )

    df["x"] = x
    df["y"] = y

    return gpd.GeoDataFrame(
        df,
        geometry=gpd.points_from_xy(df["x"], df["y"]),
        crs=None,
    )


def assign_ordered_zone_ids(cells):
    cells = cells.copy()

    cells["ring_order"] = cells["ring_label"].map(RING_ORDER).fillna(999)
    cells["centroid"] = cells.geometry.centroid
    cells["centroid_x"] = cells["centroid"].x
    cells["centroid_y"] = cells["centroid"].y

    cells = cells.sort_values(
        by=["waterhole_id", "ring_order", "centroid_y", "centroid_x"],
        ascending=[True, True, True, True],
    ).reset_index(drop=True)

    cells["cell_index_within_wh"] = cells.groupby("waterhole_id").cumcount() + 1
    cells["cell_id"] = np.arange(1, len(cells) + 1)
    cells["zone_id"] = (
        "WH"
        + cells["waterhole_id"].astype(int).astype(str)
        + "_"
        + cells["cell_index_within_wh"].astype(int).astype(str)
    )

    return cells


def save_cell_raster_values(cells, pixel_points_gdf, out_csv=OUTPUT_CSV):
    zone_polys = cells[
        [
            "cell_id",
            "zone_id",
            "waterhole_id",
            "waterhole_name",
            "ring_label",
            "geometry",
        ]
    ].copy()

    joined = gpd.sjoin(
        pixel_points_gdf[["value", "geometry"]],
        zone_polys,
        how="left",
        predicate="within",
    )

    grouped = (
        joined.dropna(subset=["zone_id"])
        .groupby("zone_id")
        .agg(
            point_count=("value", "size"),
            cell_value_mean=("value", "mean"),
            cell_value_min=("value", "min"),
            cell_value_max=("value", "max"),
            cell_value_std=("value", "std"),
        )
        .reset_index()
    )

    out = cells[
        [
            "cell_id",
            "zone_id",
            "waterhole_id",
            "waterhole_name",
            "ring_label",
            "geometry",
        ]
    ].copy()

    out = out.merge(grouped, on="zone_id", how="left")

    out["point_count"] = out["point_count"].fillna(0).astype(int)
    out["cell_value_mean"] = out["cell_value_mean"].fillna(0.0)
    out["cell_value_min"] = out["cell_value_min"].fillna(0.0)
    out["cell_value_max"] = out["cell_value_max"].fillna(0.0)
    out["cell_value_std"] = out["cell_value_std"].fillna(0.0)

    out["normalized_score"] = minmax_scale(out["cell_value_mean"]).fillna(0.0)

    out = out.drop(columns=["geometry"])

    out = out[
        [
            "cell_id",
            "zone_id",
            "waterhole_id",
            "waterhole_name",
            "ring_label",
            "point_count",
            "cell_value_mean",
            "cell_value_min",
            "cell_value_max",
            "cell_value_std",
            "normalized_score",
        ]
    ]

    out.to_csv(out_csv, index=False)
    print(f"Saved {out_csv}")


def main():
    print("Loading layers...")
    boundary, waterholes, voronoi, mgmt = load_layers()

    print("Adding outer residual cells...")
    all_cells = (
        add_outer_residual_cells(voronoi, mgmt)
        if INCLUDE_OUTER_RESIDUAL
        else mgmt.copy()
    )

    print("Assigning ordered zone IDs...")
    all_cells = assign_ordered_zone_ids(all_cells)

    print("Loading and rescaling sampled pixel-value coordinates...")
    target_bounds = all_cells.total_bounds
    pixel_points_gdf = load_pixel_value_points(
        PIXEL_VALUES_CSV, target_bounds=target_bounds
    )

    print("Saving average sampled raster values by cell...")
    save_cell_raster_values(all_cells, pixel_points_gdf, out_csv=OUTPUT_CSV)

    print("\nDone ✅")
    print(f"Saved: {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
