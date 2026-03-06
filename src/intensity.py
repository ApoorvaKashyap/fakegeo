"""Faker provider for godda_godda_intensity.geojson — cropping intensity data.

Schema (53 properties):
  area_in_ha (float), id (int), uid (str), sum (float),
  total_cropable_area_ever_hydroyear_2017_2024 (float),
  For years 2017-2024:
    cropping_intensity_YYYY (float)
    doubly_cropped_area_YYYY (float)
    single_cropped_area_YYYY (float)
    single_kharif_cropped_area_YYYY (float)
    single_non_kharif_cropped_area_YYYY (float)
    triply_cropped_area_YYYY (float)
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

YEARS = list(range(2017, 2025))  # 2017 to 2024


class IntensityProvider(BaseProvider):
    """Generate fake cropping intensity data matching godda_godda_intensity schema."""

    def generate_intensity(self, area_in_ha: float) -> dict:
        """Generate a single fake cropping intensity feature's properties."""
        area = area_in_ha
        props: dict = {"area_in_ha": area}

        total_sum = 0.0
        for year in YEARS:
            # Cropping intensity (ratio, typically 1.0 - 2.5)
            intensity = round(uniform(0.8, 2.5), 6)
            props[f"cropping_intensity_{year}"] = intensity

            # Various cropped area types
            doubly = round(uniform(100.0, 900.0), 6)
            single = round(uniform(200.0, 800.0), 6)
            single_kharif = round(uniform(50.0, 600.0), 6)
            single_non_kharif = round(uniform(0.0, 300.0), 6)
            triply = round(uniform(0.0, 100.0), 6)

            props[f"doubly_cropped_area_{year}"] = doubly
            props[f"single_cropped_area_{year}"] = single
            props[f"single_kharif_cropped_area_{year}"] = single_kharif
            props[f"single_non_kharif_cropped_area_{year}"] = single_non_kharif
            props[f"triply_cropped_area_{year}"] = triply

            total_sum += intensity

        props["id"] = randint(800000, 900000)
        props["sum"] = round(total_sum, 6)
        props["total_cropable_area_ever_hydroyear_2017_2024"] = round(
            uniform(500.0, 2000.0), 6
        )

        return props


def generate_geojson(
    num_features: int = 54,
    output_path: str | None = None,
    uid_pool: list[tuple[str, dict, float]] | None = None,
) -> dict:
    """Generate a complete fake GeoJSON FeatureCollection for cropping intensity data."""
    faker = Faker()
    faker.add_provider(IntensityProvider)

    if uid_pool is None:
        uid_pool = generate_uid_pool(num_features)

    features = []
    for uid, geom, area_in_ha in uid_pool:
        props = faker.generate_intensity(area_in_ha)
        props["uid"] = uid
        features.append(make_feature(props, geom))

    collection = make_feature_collection(features)

    if output_path:
        write_geojson(collection, output_path)

    return collection


if __name__ == "__main__":
    result = generate_geojson(output_path="godda/fake_godda_godda_intensity.geojson")
    print(f"Generated {len(result['features'])} intensity features")
    print(json.dumps(result["features"][0]["properties"], indent=2))
