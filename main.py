"""Generate per-layer GeoParquet files directly using DuckDB.

Reads MWS UIDs/geometry from a source parquet in batches,
generates fake data via Faker providers, and writes per-layer
parquet files — skipping the GeoJSON intermediate entirely.
"""

import os

import duckdb
from faker import Faker
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from src.aquifer_vector import AquiferVectorProvider
from src.cluster import ClusterProvider
from src.deltaG_fortnight import DeltaGFortnightProvider
from src.deltaG_well_depth import DeltaGWellDepthProvider
from src.intensity import IntensityProvider
from src.soge_vector import SogeVectorProvider

MWS_SOURCE = "../test-data/MWSv2.parquet"
OUTPUT_DIR = "parquet"
BATCH_SIZE = 10_000

# (file_stem, provider_class, generate_method_name)
LAYERS = [
    ("fake_aquifer_vector_godda_godda", AquiferVectorProvider, "generate_aquifer_vector"),
    ("fake_godda_godda_cluster", ClusterProvider, "generate_cluster"),
    ("fake_deltaG_fortnight_godda_godda", DeltaGFortnightProvider, "generate_deltaG_fortnight"),
    ("fake_deltaG_well_depth_godda_godda", DeltaGWellDepthProvider, "generate_deltaG_well_depth"),
    ("fake_godda_godda_intensity", IntensityProvider, "generate_intensity"),
    ("fake_soge_vector_godda_godda", SogeVectorProvider, "generate_soge"),
]


def main() -> None:
    console = Console()
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    con = duckdb.connect()
    con.install_extension("spatial")
    con.load_extension("spatial")

    # ── Read MWS source ──────────────────────────────────────────────
    # Keep geometry in DuckDB; only pull (uid, area_in_ha) into Python.
    con.execute(f"""
        CREATE TABLE mws AS
        SELECT uid, geom AS geometry, area_in_ha
        FROM read_parquet('{MWS_SOURCE}')
    """)
    total = con.execute("SELECT count(*) FROM mws").fetchone()[0]
    console.print(
        f"[bold]Loaded [cyan]{total:,}[/] MWS records from [yellow]{MWS_SOURCE}[/]"
    )

    # ── Generate each layer ──────────────────────────────────────────
    for layer_stem, provider_cls, method_name in LAYERS:
        console.print(f"\n[bold blue]── {layer_stem} ──")

        faker = Faker()
        faker.add_provider(provider_cls)
        gen_method = getattr(faker, method_name)

        first_batch = True
        table_name = layer_stem.replace("-", "_")

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("Generating…", total=total)

            for offset in range(0, total, BATCH_SIZE):
                # Pull a batch of (uid, area_in_ha) into Python
                batch = con.execute(
                    f"SELECT uid, area_in_ha FROM mws "
                    f"LIMIT {BATCH_SIZE} OFFSET {offset}"
                ).fetchall()

                # Generate fake properties for each row
                rows = []
                for uid, area_in_ha in batch:
                    props = gen_method(area_in_ha)
                    props["uid"] = uid
                    rows.append(props)

                # Push batch into DuckDB via pyarrow
                import pyarrow as pa

                # Build Arrow table from list of dicts
                arrow_table = pa.Table.from_pylist(rows)

                if first_batch:
                    con.execute(
                        f"CREATE TABLE {table_name} AS "
                        f"SELECT * FROM arrow_table"
                    )
                    first_batch = False
                else:
                    con.execute(
                        f"INSERT INTO {table_name} SELECT * FROM arrow_table"
                    )

                progress.update(task, advance=len(batch))

        # ── Export to parquet with geometry + bbox ────────────────────
        output_path = f"{OUTPUT_DIR}/{layer_stem}.parquet"
        con.execute(f"""
            COPY (
                SELECT
                    l.*,
                    m.geometry,
                    STRUCT_PACK(
                        xmin := ST_XMin(ST_GeomFromWKB(m.geometry)),
                        ymin := ST_YMin(ST_GeomFromWKB(m.geometry)),
                        xmax := ST_XMax(ST_GeomFromWKB(m.geometry)),
                        ymax := ST_YMax(ST_GeomFromWKB(m.geometry))
                    ) AS bbox
                FROM {table_name} l
                JOIN mws m USING (uid)
            ) TO '{output_path}' (FORMAT PARQUET)
        """)

        # Row count sanity check
        n = con.execute(
            f"SELECT count(*) FROM read_parquet('{output_path}')"
        ).fetchone()[0]
        console.print(f"  [green]✓[/] {output_path}  ({n:,} rows)")

        # Free memory
        con.execute(f"DROP TABLE {table_name}")

    con.close()
    console.print("\n[bold green]✅ All per-layer parquets generated!")
    console.print(
        "[dim]Run [bold]uv run python merge_parquets.py[/bold] "
        "to produce the four merged output structures.[/dim]"
    )


if __name__ == "__main__":
    main()
