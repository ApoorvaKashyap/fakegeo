"""Faker provider for deltaG_fortnight_godda_godda.geojson — fortnightly water balance data.

Schema (211 properties):
  Date-keyed properties (YYYY-MM-DD, every 14 days from 2017-07-01 to ~2023-09-16)
  Each date value is a JSON string: {"DeltaG": float, "ET": float, "Precipitation": float, "RunOff": float, "G": float}
  Plus: area_in_ha (float), id (int), uid (str)
Geometry: MultiPolygon | Features: 54
"""

import json
from datetime import date, timedelta
from random import randint, uniform

from faker import Faker
from faker.providers import BaseProvider

from src.geometry import (
    generate_uid_pool,
    make_feature,
    make_feature_collection,
    write_geojson,
)


# Pre-compute the fortnightly date keys (every 14 days from 2017-07-01)
def _generate_date_keys(
    start: date = date(2017, 7, 1),
    end: date = date(2023, 9, 16),
) -> list[str]:
    """Generate fortnightly date keys from start to end."""
    keys = []
    current = start
    while current <= end:
        keys.append(current.isoformat())
        current += timedelta(days=14)
    return keys


DATE_KEYS = _generate_date_keys()


class DeltaGFortnightProvider(BaseProvider):
    """Generate fake fortnightly DeltaG water balance data."""

    def _generate_water_balance_json(self) -> str:
        """Generate a JSON string with DeltaG, ET, Precipitation, RunOff, G."""
        et = round(uniform(1.0, 90.0), 6)
        precipitation = round(uniform(0.0, 250.0), 6)
        runoff = round(uniform(0.0, precipitation * 0.4), 6)
        delta_g = round(precipitation - et - runoff + uniform(-50, 50), 6)
        g = round(uniform(-100, 300), 6)

        return json.dumps(
            {
                "DeltaG": delta_g,
                "ET": et,
                "Precipitation": precipitation,
                "RunOff": runoff,
                "G": g,
            }
        )

    def generate_deltaG_fortnight(self, area_in_ha: float) -> dict:
        """Generate a single fake fortnightly DeltaG feature's properties."""
        props: dict = {}

        # Generate fortnightly water balance data for each date key
        for date_key in DATE_KEYS:
            props[date_key] = self._generate_water_balance_json()

        # Common metadata fields
        props["area_in_ha"] = area_in_ha
        props["id"] = randint(800000, 900000)

        return props


def generate_geojson(
    num_features: int = 54,
    output_path: str | None = None,
    uid_pool: list[tuple[str, dict, float]] | None = None,
) -> dict:
    """Generate a complete fake GeoJSON FeatureCollection for fortnightly DeltaG data."""
    faker = Faker()
    faker.add_provider(DeltaGFortnightProvider)

    if uid_pool is None:
        uid_pool = generate_uid_pool(num_features)

    features = []
    for uid, geom, area_in_ha in uid_pool:
        props = faker.generate_deltaG_fortnight(area_in_ha)
        props["uid"] = uid
        features.append(make_feature(props, geom))

    collection = make_feature_collection(features)

    if output_path:
        write_geojson(collection, output_path)

    return collection


if __name__ == "__main__":
    result = generate_geojson(
        output_path="godda/fake_deltaG_fortnight_godda_godda.geojson"
    )
    print(f"Generated {len(result['features'])} fortnightly DeltaG features")
    print(f"Date keys per feature: {len(DATE_KEYS)}")
    sample = result["features"][0]["properties"]
    first_date = DATE_KEYS[0]
    print(f"Sample [{first_date}]: {sample[first_date]}")
