"""Faker provider for deltaG_well_depth_godda_godda.geojson — annual well depth water balance data.

Schema (16 properties):
  2017_2018..2024_2025 (str — JSON with DeltaG, ET, Precipitation, RunOff, G)
  Net2017_22, Net2018_23, Net2019_24, Net2020_25 (float)
  area_in_ha (float), id (int), uid (str)
Geometry: MultiPolygon | Features: 54
"""

import json
from random import randint, uniform

from faker import Faker
from faker.providers import BaseProvider

from src.geometry import (
    generate_uid_pool,
    make_feature,
    make_feature_collection,
    write_geojson,
)

YEAR_KEYS = [
    "2017_2018",
    "2018_2019",
    "2019_2020",
    "2020_2021",
    "2021_2022",
    "2022_2023",
    "2023_2024",
    "2024_2025",
]

NET_KEYS = ["Net2017_22", "Net2018_23", "Net2019_24", "Net2020_25"]


class DeltaGWellDepthProvider(BaseProvider):
    """Generate fake annual DeltaG well depth water balance data."""

    def _generate_annual_balance_json(self) -> str:
        """Generate a JSON string with annual DeltaG, ET, Precipitation, RunOff, G."""
        et = round(uniform(400.0, 900.0), 6)
        precipitation = round(uniform(600.0, 1500.0), 6)
        runoff = round(uniform(0.0, precipitation * 0.3), 6)
        delta_g = round(precipitation - et - runoff + uniform(-100, 100), 6)
        g = round(uniform(-200, 500), 6)

        return json.dumps(
            {
                "DeltaG": delta_g,
                "ET": et,
                "Precipitation": precipitation,
                "RunOff": runoff,
                "G": g,
            }
        )

    def generate_deltaG_well_depth(self, area_in_ha: float) -> dict:
        """Generate a single fake well depth DeltaG feature's properties."""
        props: dict = {}

        # Annual water balance JSON strings
        for year_key in YEAR_KEYS:
            props[year_key] = self._generate_annual_balance_json()

        # Net values (5-year rolling averages)
        for net_key in NET_KEYS:
            props[net_key] = round(uniform(-50.0, 100.0), 6)

        # Common metadata
        props["area_in_ha"] = area_in_ha
        props["id"] = randint(800000, 900000)

        return props


def generate_geojson(
    num_features: int = 54,
    output_path: str | None = None,
    uid_pool: list[tuple[str, dict, float]] | None = None,
) -> dict:
    """Generate a complete fake GeoJSON FeatureCollection for well depth DeltaG data."""
    faker = Faker()
    faker.add_provider(DeltaGWellDepthProvider)

    if uid_pool is None:
        uid_pool = generate_uid_pool(num_features)

    features = []
    for uid, geom, area_in_ha in uid_pool:
        props = faker.generate_deltaG_well_depth(area_in_ha)
        props["uid"] = uid
        features.append(make_feature(props, geom))

    collection = make_feature_collection(features)

    if output_path:
        write_geojson(collection, output_path)

    return collection


if __name__ == "__main__":
    result = generate_geojson(
        output_path="godda/fake_deltaG_well_depth_godda_godda.geojson"
    )
    print(f"Generated {len(result['features'])} well depth DeltaG features")
    print(json.dumps(result["features"][0]["properties"], indent=2))
