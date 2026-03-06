"""Generate fake GeoJSON data for all Godda district datasets."""

import os

from rich.console import Console
from rich.table import Table

from src.aquifer_vector import generate_geojson as gen_aquifer
from src.cluster import generate_geojson as gen_cluster
from src.deltaG_fortnight import generate_geojson as gen_deltaG_fortnight
from src.deltaG_well_depth import generate_geojson as gen_deltaG_well_depth
from src.geometry import generate_uid_pool
from src.intensity import generate_geojson as gen_intensity
from src.soge_vector import generate_geojson as gen_soge

NUM_FEATURES = 5000

GENERATORS = {
    "aquifer_vector_godda_godda": gen_aquifer,
    "godda_godda_cluster": gen_cluster,
    "deltaG_fortnight_godda_godda": gen_deltaG_fortnight,
    "deltaG_well_depth_godda_godda": gen_deltaG_well_depth,
    "godda_godda_intensity": gen_intensity,
    "soge_vector_godda_godda": gen_soge,
}


def main() -> None:
    console = Console()

    console.print(f"[bold]Generating shared UID pool ({NUM_FEATURES:,} entries)…")
    uid_pool = generate_uid_pool(NUM_FEATURES)

    table = Table(title="Fake GeoJSON Generation")
    table.add_column("Dataset", style="cyan")
    table.add_column("Features", style="green", justify="right")
    table.add_column("Output File", style="yellow")

    os.makedirs("output", exist_ok=True)

    for name, gen_fn in GENERATORS.items():
        output_path = f"output/fake_{name}.geojson"
        result = gen_fn(output_path=output_path, uid_pool=uid_pool)
        table.add_row(name, str(len(result["features"])), output_path)

    console.print(table)
    console.print("[bold green]✓ All fake GeoJSON files generated with shared UIDs!")


if __name__ == "__main__":
    main()
