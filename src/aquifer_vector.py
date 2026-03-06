"""Faker provider for aquifer_vector_godda_godda.geojson — aquifer boundary data.

Schema (30 properties):
  %_area_aquifer (float), Age (str), Lithology_ (int), Major_Aq_1 (str),
  Major_Aqui (str), Principal_ (str), Recommende (int), aquifer_class (str),
  aquifer_count (int), area_in_ha (float), area_re (int), avg_mbgl (str),
  id (int), intersection_area_ha (float), m2_perday (str), m3_per_day (str),
  mbgl (str), newcode14 (str), newcode43 (str), objectid (int), pa_order (int),
  per_cm (str), state (str), system (str), test (str), uid (str),
  weighted_contribution (float), y_value (float), yeild__ (float), zone_m (str)
Geometry: MultiPolygon | Features: 107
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


class AquiferVectorProvider(BaseProvider):
    """Generate fake aquifer vector data matching aquifer_vector_godda_godda schema."""

    AGES = [
        "Azoic to Proterozoic",
        "Proterozoic",
        "Quaternary",
        "Archean",
        "Pre-Cambrian",
        "Recent",
    ]
    MAJOR_AQ_CODES = ["SC01", "SC02", "AL01", "AL02", "GN01", "GN02", "QT01"]
    MAJOR_AQUIFERS = [
        "Schist - Weathered, Jointed",
        "Granite Gneiss - Weathered, Fractured",
        "Alluvium - Sand, Gravel",
        "Quartzite - Fractured",
        "Laterite - Vesicular",
    ]
    PRINCIPALS = ["Schist", "Granite Gneiss", "Alluvium", "Quartzite", "Laterite"]
    AQUIFER_CLASSES = ["Hard-Rock", "Soft-Rock", "Alluvial"]
    AVG_MBGL_RANGES = ["0 - 2", "2 - 5", "5 - 10", "10 - 20", "20 - 40"]
    M2_PERDAY_RANGES = ["1 - 10", "4 - 80", "10 - 50", "50 - 200", "100 - 500"]
    M3_PERDAY_RANGES = ["1 - 10", "5 - 50", "10 - 100", "50 - 500"]
    MBGL_RANGES = ["2 - 5", "5 - 10", "10 - 20", "20 - 40"]
    STATES = ["Jharkhand"]
    SYSTEMS = ["Chotanagpur Gneissic Complex", "Rajmahal Traps", "Alluvial"]
    ZONE_M_VALUES = ["0 - 10", "10 - 20", "20 - 50"]
    PER_CM_VALUES = ["10-4 - 10-2", "10-6 - 10-4", "10-3 - 10-1"]

    def generate_aquifer_vector(self, area_in_ha: float) -> dict:
        """Generate a single fake aquifer vector feature's properties."""
        area = area_in_ha

        return {
            "%_area_aquifer": round(uniform(0.1, 100.0), 6),
            "Age": choice(self.AGES),
            "Lithology_": randint(1, 10),
            "Major_Aq_1": choice(self.MAJOR_AQ_CODES),
            "Major_Aqui": choice(self.MAJOR_AQUIFERS),
            "Principal_": choice(self.PRINCIPALS),
            "Recommende": randint(1, 20),
            "aquifer_class": choice(self.AQUIFER_CLASSES),
            "aquifer_count": randint(1, 5),
            "area_in_ha": area,
            "area_re": int(area),
            "avg_mbgl": choice(self.AVG_MBGL_RANGES),
            "id": randint(800000, 900000),
            "intersection_area_ha": round(uniform(10.0, area), 6),
            "m2_perday": choice(self.M2_PERDAY_RANGES),
            "m3_per_day": choice(self.M3_PERDAY_RANGES),
            "mbgl": choice(self.MBGL_RANGES),
            "newcode14": f"SC{randint(1, 99):02d}",
            "newcode43": f"AL{randint(1, 99):02d}",
            "objectid": randint(1, 5000),
            "pa_order": randint(1, 10),
            "per_cm": choice(self.PER_CM_VALUES),
            "state": choice(self.STATES),
            "system": choice(self.SYSTEMS),
            "test": f"test_{randint(1, 100)}",
            "weighted_contribution": round(uniform(0.01, 1.0), 6),
            "y_value": round(uniform(0.0, 100.0), 6),
            "yeild__": round(uniform(0.1, 50.0), 6),
            "zone_m": choice(self.ZONE_M_VALUES),
        }


def generate_geojson(
    num_features: int = 107,
    output_path: str | None = None,
    uid_pool: list[tuple[str, dict, float]] | None = None,
) -> dict:
    """Generate a complete fake GeoJSON FeatureCollection for aquifer data."""
    faker = Faker()
    faker.add_provider(AquiferVectorProvider)

    if uid_pool is None:
        uid_pool = generate_uid_pool(num_features)

    features = []
    for uid, geom, area_in_ha in uid_pool:
        props = faker.generate_aquifer_vector(area_in_ha)
        props["uid"] = uid
        features.append(make_feature(props, geom))

    collection = make_feature_collection(features)

    if output_path:
        write_geojson(collection, output_path)

    return collection


if __name__ == "__main__":
    result = generate_geojson(
        output_path="godda/fake_aquifer_vector_godda_godda.geojson"
    )
    print(f"Generated {len(result['features'])} aquifer vector features")
    print(json.dumps(result["features"][0], indent=2))
