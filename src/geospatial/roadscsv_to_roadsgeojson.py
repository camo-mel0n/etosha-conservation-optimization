import os
import csv
import json
from collections import defaultdict

BOUNDARY_CSV = "data/raw/boundary_vertices.csv"
WATERHOLES_CSV = "data/raw/waterholes.csv"
ROADS_CSV = "data/raw/roads.csv"
CAMPS_CSV = "data/raw/camps.csv"

BOUNDARY_GEOJSON = "data/geospatial/etosha_boundary.geojson"
WATERHOLES_GEOJSON = "data/geospatial/etosha_waterholes.geojson"
ROADS_GEOJSON = "data/geospatial/etosha_roads.geojson"
CAMPS_GEOJSON = "data/geospatial/etosha_camps.geojson"


def read_csv_rows(path):
    with open(path, "r", newline="") as f:
        return list(csv.DictReader(f))


def write_geojson(path, name, features):
    geojson = {
        "type": "FeatureCollection",
        "name": name,
        "features": features,
    }
    with open(path, "w") as f:
        json.dump(geojson, f, indent=2)
    print(f"Saved {path}")


def convert_boundary():
    if not os.path.exists(BOUNDARY_CSV):
        return

    rows = read_csv_rows(BOUNDARY_CSV)
    if not rows:
        return

    rows = sorted(rows, key=lambda r: int(r["order"]))
    coords = [[float(r["x"]), float(r["y"])] for r in rows]

    # close polygon if needed
    if coords[0] != coords[-1]:
        coords.append(coords[0])

    features = [
        {
            "type": "Feature",
            "properties": {"name": "Etosha Boundary"},
            "geometry": {
                "type": "Polygon",
                "coordinates": [coords],
            },
        }
    ]

    write_geojson(BOUNDARY_GEOJSON, "etosha_boundary", features)


def convert_waterholes():
    if not os.path.exists(WATERHOLES_CSV):
        return

    rows = read_csv_rows(WATERHOLES_CSV)
    if not rows:
        return

    features = []
    for r in rows:
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "id": int(r["id"]),
                    "name": r["name"],
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(r["x"]), float(r["y"])],
                },
            }
        )

    write_geojson(WATERHOLES_GEOJSON, "etosha_waterholes", features)


def convert_camps():
    if not os.path.exists(CAMPS_CSV):
        return

    rows = read_csv_rows(CAMPS_CSV)
    if not rows:
        return

    features = []
    for r in rows:
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "id": int(r["id"]),
                    "name": r["name"],
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(r["x"]), float(r["y"])],
                },
            }
        )

    write_geojson(CAMPS_GEOJSON, "etosha_camps", features)


def simplify_road_points(points):
    """
    Optional light simplification to avoid huge noisy line strings.
    Keeps:
    - first point
    - last point
    - points where direction changes enough
    """
    if len(points) <= 2:
        return points

    kept = [points[0]]

    for i in range(1, len(points) - 1):
        x1, y1 = points[i - 1]
        x2, y2 = points[i]
        x3, y3 = points[i + 1]

        dx1, dy1 = x2 - x1, y2 - y1
        dx2, dy2 = x3 - x2, y3 - y2

        cross = abs(dx1 * dy2 - dy1 * dx2)
        manhattan1 = abs(dx1) + abs(dy1)
        manhattan2 = abs(dx2) + abs(dy2)

        # keep point if turn/change is noticeable
        if cross > 500 or manhattan1 > 120 or manhattan2 > 120:
            kept.append(points[i])

    kept.append(points[-1])
    return kept


def convert_roads():
    if not os.path.exists(ROADS_CSV):
        return

    rows = read_csv_rows(ROADS_CSV)
    if not rows:
        return

    grouped = defaultdict(list)
    for r in rows:
        grouped[r["road_id"]].append((int(r["order"]), float(r["x"]), float(r["y"])))

    features = []
    for road_id in sorted(grouped.keys()):
        pts = sorted(grouped[road_id], key=lambda t: t[0])
        coords = [[x, y] for _, x, y in pts]

        # optional: lightly simplify so output looks more like your old geojson
        # coords = simplify_road_points(coords)

        if len(coords) < 2:
            continue

        features.append(
            {
                "type": "Feature",
                "properties": {"road_id": road_id},
                "geometry": {
                    "type": "LineString",
                    "coordinates": coords,
                },
            }
        )

    write_geojson(ROADS_GEOJSON, "etosha_roads", features)


def main():
    convert_boundary()
    convert_waterholes()
    convert_camps()
    convert_roads()
    print("Done.")


if __name__ == "__main__":
    main()
