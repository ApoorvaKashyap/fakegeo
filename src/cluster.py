"""Faker provider for godda_godda_cluster.geojson — terrain cluster data.

Schema (9 properties):
  area_in_ha (float), hill_slope (int), id (int), plain_area (float),
  ridge_area (float), slopy_area (float), terrainClu (int), uid (str),
  valley_are (float)
Geometry: MultiPolygon | Features: 54
"""

import json
from random import choice, randint, uniform

from faker import Faker
from faker.providers import BaseProvider

from src.geometry import (
    generate_uid_pool,
    make_feature,
    make_feature_collection,
    write_geojson,
)


class ClusterProvider(BaseProvider):
    """Generate fake terrain cluster data matching godda_godda_cluster schema."""

    TERRAIN_CLUSTERS = [1, 2, 3, 4, 5]

    def generate_cluster(self, area_in_ha: float) -> dict:
        """Generate a single fake cluster feature's properties."""
        area = area_in_ha
        plain = round(uniform(0.0, 100.0), 6)
        ridge = round(uniform(0.0, 20.0), 6)
        slopy = round(uniform(0.0, 5.0), 6)
        valley = round(uniform(0.0, 10.0), 6)

        return {
            "area_in_ha": area,
            "hill_slope": randint(0, 30),
            "id": randint(800000, 900000),
            "plain_area": plain,
            "ridge_area": ridge,
            "slopy_area": slopy,
            "terrainClu": choice(self.TERRAIN_CLUSTERS),
            "valley_are": valley,
        }


def generate_geojson(
    num_features: int = 54,
    output_path: str | None = None,
    uid_pool: list[tuple[str, dict, float]] | None = None,
) -> dict:
    """Generate a complete fake GeoJSON FeatureCollection for cluster data."""
    faker = Faker()
    faker.add_provider(ClusterProvider)

    if uid_pool is None:
        uid_pool = generate_uid_pool(num_features)

    features = []
    for uid, geom, area_in_ha in uid_pool:
        props = faker.generate_cluster(area_in_ha)
        props["uid"] = uid
        features.append(make_feature(props, geom))

    collection = make_feature_collection(features)

    if output_path:
        write_geojson(collection, output_path)

    return collection


if __name__ == "__main__":
    result = generate_geojson(output_path="godda/fake_godda_godda_cluster.geojson")
    print(f"Generated {len(result['features'])} cluster features")
    print(json.dumps(result["features"][0], indent=2))
