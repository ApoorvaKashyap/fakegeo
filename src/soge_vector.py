"""Faker provider for soge_vector_godda_godda.geojson — Stage of Groundwater Exploitation data.

Schema (18 properties):
  agwd_dom_i (float), agwd_irr (float), agwd_tot (float), ar_gwr_tot (float),
  area_in_ha (float), class (str), code (int), max_intersection_area_ha (float),
  na_gwa (float), nat_discha (float), pct_area_soge (float), sgw_dev_pe (float),
  soge_block (str), soge_district (str), soge_objectid (int), soge_state (str),
  soge_tehsil (str), uid (str)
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


class SogeVectorProvider(BaseProvider):
    """Generate fake SOGE (Stage of Groundwater Exploitation) vector data."""

    CLASSES = ["Safe", "Semi-Critical", "Critical", "Over-Exploited"]
    BLOCKS = [
        "Sunderpahari",
        "Godda",
        "Boarijore",
        "Mahagama",
        "Pathargama",
        "Poreyahat",
        "Meherma",
        "Thakurgangti",
        "Bashantrai",
    ]
    DISTRICTS = ["Godda"]
    STATES = ["Jharkhand"]
    TEHSILS = [
        "Godda",
        "Sunderpahari",
        "Mahagama",
        "Poreyahat",
        "Boarijore",
        "Pathargama",
        "Meherma",
    ]

    def generate_soge(self, area_in_ha: float) -> dict:
        """Generate a single fake SOGE feature's properties."""
        agwd_irr = round(uniform(10.0, 300.0), 2)
        agwd_dom = round(uniform(20.0, 200.0), 4)
        agwd_tot = round(agwd_irr + agwd_dom, 2)

        return {
            "agwd_dom_i": agwd_dom,
            "agwd_irr": agwd_irr,
            "agwd_tot": agwd_tot,
            "ar_gwr_tot": round(uniform(500.0, 5000.0), 2),
            "area_in_ha": area_in_ha,
            "class": choice(self.CLASSES),
            "code": randint(1, 4),
            "max_intersection_area_ha": round(uniform(50.0, 1800.0), 6),
            "na_gwa": round(uniform(500.0, 5000.0), 2),
            "nat_discha": round(uniform(50.0, 500.0), 1),
            "pct_area_soge": round(uniform(50.0, 100.0), 6),
            "sgw_dev_pe": round(uniform(5.0, 80.0), 4),
            "soge_block": choice(self.BLOCKS),
            "soge_district": choice(self.DISTRICTS),
            "soge_objectid": randint(500, 700),
            "soge_state": choice(self.STATES),
            "soge_tehsil": choice(self.TEHSILS),
        }


def generate_geojson(
    num_features: int = 54,
    output_path: str | None = None,
    uid_pool: list[tuple[str, dict, float]] | None = None,
) -> dict:
    """Generate a complete fake GeoJSON FeatureCollection for SOGE data."""
    faker = Faker()
    faker.add_provider(SogeVectorProvider)

    if uid_pool is None:
        uid_pool = generate_uid_pool(num_features)

    features = []
    for uid, geom, area_in_ha in uid_pool:
        props = faker.generate_soge(area_in_ha)
        props["uid"] = uid
        features.append(make_feature(props, geom))

    collection = make_feature_collection(features)

    if output_path:
        write_geojson(collection, output_path)

    return collection


if __name__ == "__main__":
    result = generate_geojson(output_path="godda/fake_soge_vector_godda_godda.geojson")
    print(f"Generated {len(result['features'])} SOGE features")
    print(json.dumps(result["features"][0], indent=2))
