import os
import warnings
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt

from shapely.geometry import Point, Polygon, LineString
from shapely.validation import explain_validity
from scipy.spatial import Voronoi

warnings.filterwarnings("ignore", category=UserWarning)

# ============================================================
# FILE NAMES
# ============================================================
BOUNDARY_FILE = "data/raw/boundary_vertices.csv"
WATERHOLES_FILE = "data/raw/waterholes.csv"
ROADS_FILE = "data/raw/roads.csv"  # optional

# ============================================================
# IMAGE-SPACE RING SETTINGS
# Much larger than before
# ============================================================
RING_BREAKS = [180, 360, 650]

# ============================================================
# MAP COLORS (matched to PM.py aesthetic)
# ============================================================
OUTSIDE_BG = "white"
PARK_FILL = "#f5f1e6"  # same park fill as PM.py
PARK_EDGE = "black"

ROAD_COLOR = "#c49a3a"  # same road color as PM.py
WATERHOLE_BLUE = "#5f8fbf"

# Ring/cell colors styled after the PM.py priority/protection palettes:
# outer cells = low priority green, middle = beige, inner = higher priority red
RING_COLORS = {
    f"0-{RING_BREAKS[0]}": "#d9b97a",  # darkest (inner)
    f"{RING_BREAKS[0]}-{RING_BREAKS[1]}": "#e6c98b",  # medium
    f"{RING_BREAKS[1]}-{RING_BREAKS[2]}": "#f2e3c6",  # lightest (outer)
}

VORONOI_COLOR = "#222222"
MGMT_COLOR = "#4a4a4a"


# ============================================================
# HELPER FUNCTIONS
# ============================================================
def check_file_exists(filename):
    if not os.path.exists(filename):
        raise FileNotFoundError(f"Missing required file: {filename}")


def load_boundary(boundary_file):
    df = pd.read_csv(boundary_file)

    required = {"order", "x", "y"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"{boundary_file} is missing columns: {missing}")

    df = df.sort_values("order")

    coords = list(zip(df["x"], df["y"]))
    if len(coords) < 3:
        raise ValueError("Boundary needs at least 3 vertices.")

    if coords[0] != coords[-1]:
        coords.append(coords[0])

    poly = Polygon(coords)

    if not poly.is_valid:
        print("Boundary polygon invalid:", explain_validity(poly))
        poly = poly.buffer(0)

    if poly.is_empty:
        raise ValueError("Boundary polygon is empty after attempting fix.")

    gdf = gpd.GeoDataFrame({"name": ["Etosha Boundary"]}, geometry=[poly])
    return gdf


def load_waterholes(waterholes_file):
    df = pd.read_csv(waterholes_file)

    required = {"id", "name", "x", "y"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"{waterholes_file} is missing columns: {missing}")

    geometry = [Point(x, y) for x, y in zip(df["x"], df["y"])]
    gdf = gpd.GeoDataFrame(df.copy(), geometry=geometry)
    return gdf


def load_roads(roads_file):
    if not os.path.exists(roads_file):
        return None

    df = pd.read_csv(roads_file)

    required = {"road_id", "order", "x", "y"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"{roads_file} is missing columns: {missing}")

    df = df.sort_values(["road_id", "order"])

    records = []
    for road_id, grp in df.groupby("road_id"):
        coords = list(zip(grp["x"], grp["y"]))
        if len(coords) >= 2:
            records.append({"road_id": road_id, "geometry": LineString(coords)})

    if not records:
        return None

    return gpd.GeoDataFrame(records)


def voronoi_finite_polygons_2d(vor, radius=None):
    if vor.points.shape[1] != 2:
        raise ValueError("Voronoi input must be 2D.")

    new_regions = []
    new_vertices = vor.vertices.tolist()

    center = vor.points.mean(axis=0)
    if radius is None:
        radius = np.ptp(vor.points, axis=0).max() * 2

    all_ridges = {}
    for (p1, p2), (v1, v2) in zip(vor.ridge_points, vor.ridge_vertices):
        all_ridges.setdefault(p1, []).append((p2, v1, v2))
        all_ridges.setdefault(p2, []).append((p1, v1, v2))

    for p1, region_idx in enumerate(vor.point_region):
        vertices = vor.regions[region_idx]

        if all(v >= 0 for v in vertices):
            new_regions.append(vertices)
            continue

        new_region = [v for v in vertices if v >= 0]
        ridges = all_ridges[p1]

        for p2, v1, v2 in ridges:
            if v1 >= 0 and v2 >= 0:
                continue

            v = v1 if v1 >= 0 else v2
            tangent = vor.points[p2] - vor.points[p1]
            tangent /= np.linalg.norm(tangent)

            normal = np.array([-tangent[1], tangent[0]])
            midpoint = vor.points[[p1, p2]].mean(axis=0)
            direction = np.sign(np.dot(midpoint - center, normal)) * normal
            far_point = vor.vertices[v] + direction * radius

            new_vertices.append(far_point.tolist())
            new_region.append(len(new_vertices) - 1)

        region_coords = np.asarray([new_vertices[v] for v in new_region])
        centroid = region_coords.mean(axis=0)
        angles = np.arctan2(
            region_coords[:, 1] - centroid[1], region_coords[:, 0] - centroid[0]
        )
        new_region = [v for _, v in sorted(zip(angles, new_region))]
        new_regions.append(new_region)

    return new_regions, np.asarray(new_vertices)


def build_voronoi_polygons(waterholes_gdf, boundary_gdf):
    if len(waterholes_gdf) < 2:
        raise ValueError("Need at least 2 waterholes for Voronoi regions.")

    coords = np.array([[geom.x, geom.y] for geom in waterholes_gdf.geometry])

    vor = Voronoi(coords)
    regions, vertices = voronoi_finite_polygons_2d(vor)

    boundary_geom = boundary_gdf.geometry.iloc[0]

    rows = []
    for i, region in enumerate(regions):
        poly = Polygon(vertices[region])
        if not poly.is_valid:
            poly = poly.buffer(0)

        clipped = poly.intersection(boundary_geom)
        if not clipped.is_empty:
            rows.append(
                {
                    "waterhole_id": waterholes_gdf.iloc[i]["id"],
                    "waterhole_name": waterholes_gdf.iloc[i]["name"],
                    "geometry": clipped,
                }
            )

    return gpd.GeoDataFrame(rows)


def build_ring_layers(waterholes_gdf, ring_breaks):
    ring_layers = {}

    previous_dist = 0
    for dist in ring_breaks:
        outer = waterholes_gdf.geometry.buffer(dist)

        if previous_dist == 0:
            ring_geoms = outer
            label = f"0-{dist}"
        else:
            inner = waterholes_gdf.geometry.buffer(previous_dist)
            ring_geoms = outer.difference(inner)
            label = f"{previous_dist}-{dist}"

        ring_gdf = gpd.GeoDataFrame(
            {
                "waterhole_id": waterholes_gdf["id"],
                "waterhole_name": waterholes_gdf["name"],
                "ring_label": label,
            },
            geometry=ring_geoms,
        )

        ring_layers[label] = ring_gdf
        previous_dist = dist

    return ring_layers


def clip_rings_to_boundary(ring_layers, boundary_gdf):
    boundary_geom = boundary_gdf.geometry.iloc[0]
    clipped_layers = {}

    for label, gdf in ring_layers.items():
        clipped = gdf.copy()
        clipped["geometry"] = clipped.geometry.intersection(boundary_geom)
        clipped = clipped[~clipped.geometry.is_empty].copy()
        clipped_layers[label] = clipped

    return clipped_layers


def build_management_cells(voronoi_gdf, ring_layers_clipped):
    rows = []

    for ring_label, ring_gdf in ring_layers_clipped.items():
        for _, vrow in voronoi_gdf.iterrows():
            vgeom = vrow.geometry
            v_id = vrow["waterhole_id"]
            v_name = vrow["waterhole_name"]

            same_wh = ring_gdf[ring_gdf["waterhole_id"] == v_id]

            for _, rrow in same_wh.iterrows():
                inter = vgeom.intersection(rrow.geometry)
                if not inter.is_empty:
                    rows.append(
                        {
                            "waterhole_id": v_id,
                            "waterhole_name": v_name,
                            "ring_label": ring_label,
                            "geometry": inter,
                        }
                    )

    mgmt = gpd.GeoDataFrame(rows)
    mgmt = mgmt[~mgmt.geometry.is_empty].copy()
    mgmt["area_units2"] = mgmt.geometry.area
    return mgmt


def plot_all_layers(
    boundary_gdf,
    roads_gdf,
    waterholes_gdf,
    voronoi_gdf,
    ring_layers_clipped,
    management_cells,
):
    fig, ax = plt.subplots(figsize=(16, 8))

    # Outside map background
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    # 1. boundary / park fill
    boundary_gdf.plot(
        ax=ax, facecolor=PARK_FILL, edgecolor=PARK_EDGE, linewidth=2.0, zorder=1
    )

    # 2. shaded management cells (non-overlapping, Voronoi-truncated)
    preferred_order = [
        f"{RING_BREAKS[1]}-{RING_BREAKS[2]}",
        f"{RING_BREAKS[0]}-{RING_BREAKS[1]}",
        f"0-{RING_BREAKS[0]}",
    ]

    if management_cells is not None and len(management_cells) > 0:
        for label in preferred_order:
            subset = management_cells[management_cells["ring_label"] == label]
            if len(subset) > 0:
                subset.plot(
                    ax=ax,
                    facecolor=RING_COLORS.get(label, "#9ecae1"),
                    edgecolor="#4a4a4a",
                    linewidth=0.28,
                    alpha=0.94,
                    zorder=2,
                )

    # 3. roads on top of shades
    if roads_gdf is not None and len(roads_gdf) > 0:
        roads_gdf.plot(
            ax=ax,
            color=ROAD_COLOR,
            linewidth=1.8,
            alpha=0.55,
            zorder=3,
        )

    # 4. Voronoi boundaries
    if voronoi_gdf is not None and len(voronoi_gdf) > 0:
        voronoi_gdf.boundary.plot(
            ax=ax,
            color=VORONOI_COLOR,
            linewidth=1.0,
            linestyle="--",
            alpha=0.75,
            zorder=4,
        )

    # 5. management cell boundaries, subtle
    if management_cells is not None and len(management_cells) > 0:
        management_cells.boundary.plot(
            ax=ax, color=MGMT_COLOR, linewidth=0.4, alpha=0.25, zorder=5
        )

    # 6. waterholes
    waterholes_gdf.plot(
        ax=ax,
        color=WATERHOLE_BLUE,
        edgecolor="#08306b",
        linewidth=0.6,
        markersize=28,
        zorder=6,
    )

    # 7. labels
    # for _, row in waterholes_gdf.iterrows():
    #     ax.text(
    #         row.geometry.x + 8,
    #         row.geometry.y - 8,
    #         str(row["name"]),
    #         fontsize=8,
    #         color="black",
    #         zorder=7,
    #     )

    ax.set_title(
        "Etosha Digitized Map",
        fontsize=15,
    )

    ax.set_aspect("equal")
    ax.invert_yaxis()
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlabel("")
    ax.set_ylabel("")

    plt.tight_layout()
    plt.show()


def export_layers(
    boundary_gdf,
    roads_gdf,
    waterholes_gdf,
    voronoi_gdf,
    ring_layers_clipped,
    management_cells,
):
    boundary_gdf.to_file("data/geospatial/etosha_boundary.geojson", driver="GeoJSON")
    waterholes_gdf.to_file("data/geospatial/etosha_waterholes.geojson", driver="GeoJSON")
    voronoi_gdf.to_file("data/geospatial/etosha_voronoi.geojson", driver="GeoJSON")

    if roads_gdf is not None and len(roads_gdf) > 0:
        roads_gdf.to_file("data/geospatial/etosha_roads.geojson", driver="GeoJSON")

    for label, gdf in ring_layers_clipped.items():
        safe = label.replace(" ", "_").replace("-", "_")
        gdf.to_file(f"rings_{safe}.geojson", driver="GeoJSON")

    if management_cells is not None and len(management_cells) > 0:
        management_cells.to_file("data/geospatial/etosha_management_cells.geojson", driver="GeoJSON")


def main():
    print("Checking files...")
    check_file_exists(BOUNDARY_FILE)
    check_file_exists(WATERHOLES_FILE)

    print("Loading layers...")
    boundary = load_boundary(BOUNDARY_FILE)
    waterholes = load_waterholes(WATERHOLES_FILE)
    roads = load_roads(ROADS_FILE)

    print("Building Voronoi regions...")
    voronoi_gdf = build_voronoi_polygons(waterholes, boundary)

    print("Building ring layers...")
    ring_layers = build_ring_layers(waterholes, RING_BREAKS)

    print("Clipping rings to boundary...")
    ring_layers_clipped = clip_rings_to_boundary(ring_layers, boundary)

    print("Building management cells...")
    management_cells = build_management_cells(voronoi_gdf, ring_layers_clipped)

    print("Exporting layers...")
    export_layers(
        boundary, roads, waterholes, voronoi_gdf, ring_layers_clipped, management_cells
    )

    print("Plotting map...")
    plot_all_layers(
        boundary, roads, waterholes, voronoi_gdf, ring_layers_clipped, management_cells
    )

    print("\nDone ✅")
    print(f"Waterholes: {len(waterholes)}")
    print(f"Voronoi polygons: {len(voronoi_gdf)}")
    print(f"Management cells: {len(management_cells)}")
    print("\nExported files:")
    print("- etosha_boundary.geojson")
    print("- etosha_waterholes.geojson")
    print("- etosha_voronoi.geojson")
    if roads is not None:
        print("- etosha_roads.geojson")
    print(f"- rings_0_{RING_BREAKS[0]}.geojson")
    print(f"- rings_{RING_BREAKS[0]}_{RING_BREAKS[1]}.geojson")
    print(f"- rings_{RING_BREAKS[1]}_{RING_BREAKS[2]}.geojson")
    print("- etosha_management_cells.geojson")


if __name__ == "__main__":
    main()
