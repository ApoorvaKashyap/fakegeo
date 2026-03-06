"""Shared helper for generating fake MultiPolygon geometries in the Godda district area."""

import json
import math
from random import randint, uniform
from typing import Any

# Approximate bounding box for Godda district, Jharkhand
LAT_MIN, LAT_MAX = 21.95, 25.35
LON_MIN, LON_MAX = 83.35, 87.95


def _random_point() -> tuple[float, float]:
    """Generate a random [lon, lat] point within Godda district bounds."""
    return (round(uniform(LON_MIN, LON_MAX), 6), round(uniform(LAT_MIN, LAT_MAX), 6))


def _random_polygon(
    center_lon: float,
    center_lat: float,
    spread: float,
    num_vertices: int = randint(10, 50),
) -> list[list[list[float]]]:
    """Generate a simple polygon using evenly-spaced angles.

    Vertices are placed at evenly-distributed angles around the
    center with randomised radii, producing a convex-ish ring
    that never self-intersects.
    """
    base_step = 2 * math.pi / num_vertices
    ring = []
    for i in range(num_vertices):
        angle = base_step * i + uniform(-base_step * 0.25, base_step * 0.25)
        radius = spread * uniform(0.4, 1.0)
        lon = round(center_lon + radius * math.cos(angle), 6)
        lat = round(center_lat + radius * math.sin(angle), 6)
        ring.append([lon, lat])

    # Close the ring
    ring.append(ring[0])
    return [ring]


def fake_multipolygon(num_polygons: int | None = None) -> dict:
    """Generate a fake MultiPolygon with non-overlapping polygons.

    Each polygon is placed in its own angular sector around a
    shared centre so the parts never overlap.
    """
    if num_polygons is None:
        num_polygons = randint(1, 3)

    # Shared anchor point and sizing
    base_lon = uniform(LON_MIN + 0.05, LON_MAX - 0.05)
    base_lat = uniform(LAT_MIN + 0.05, LAT_MAX - 0.05)
    spread = uniform(0.005, 0.02)

    if num_polygons == 1:
        polygons = [_random_polygon(base_lon, base_lat, spread, randint(4, 8))]
    else:
        sector = 2 * math.pi / num_polygons
        offset_dist = spread * 2.5
        polygons = []
        for i in range(num_polygons):
            angle = sector * i + uniform(0, sector * 0.3)
            c_lon = base_lon + offset_dist * math.cos(angle)
            c_lat = base_lat + offset_dist * math.sin(angle)
            poly = _random_polygon(c_lon, c_lat, spread, randint(4, 8))
            polygons.append(poly)

    return {"type": "MultiPolygon", "coordinates": polygons}


def read_mws(file: str, n: int | None = None) -> list[tuple[Any, Any]]:
    """read the MWS Parquet File and return a list of (uid, geometry) pairs."""
    import geopandas as gpd
    from shapely.geometry import mapping

    gdf = gpd.read_parquet(file)
    gdf.set_crs(epsg=4326, inplace=True)

    if n is not None and len(gdf) > n:
        gdf = gdf.sample(n=n)

    return list(zip(gdf["uid"], gdf["geom"].apply(mapping), gdf["area_in_ha"]))

def generate_uid_pool(
    n: int | None = None,
    file_path: str | None = None,
) -> list[tuple[str, dict]]:
    """Generate shared (uid, geometry) pairs.

    When *file_path* is given, reads UIDs/geometries from the
    parquet file.  Pass *n* to sample a subset; omit it (or pass
    None) to use every record in the file.

    Without *file_path*, generates *n* random pairs.
    """
    if file_path:
        return read_mws(file_path, n=n)

    return [
        (f"{randint(10, 99)}_{randint(100000, 999999)}", fake_multipolygon(), round(uniform(50.0, 3000.0), 6))
        for _ in range(n)
    ]


def make_feature(properties: dict, geometry: dict | None = None) -> dict:
    """Wrap properties and geometry into a GeoJSON Feature."""
    if geometry is None:
        geometry = fake_multipolygon()
    return {"type": "Feature", "properties": properties, "geometry": geometry}


def make_feature_collection(features: list[dict]) -> dict:
    """Wrap a list of features into a GeoJSON FeatureCollection."""
    return {"type": "FeatureCollection", "features": features}


def write_geojson(collection: dict, filepath: str) -> None:
    """Write a GeoJSON FeatureCollection to a file."""
    with open(filepath, "w") as f:
        json.dump(collection, f, indent=2)
