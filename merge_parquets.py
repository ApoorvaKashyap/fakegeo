"""Merge all GeoParquet files on uid into two outputs.

1. merged.parquet        — keeps date columns as JSON strings (structs)
2. merged_flat.parquet   — JSON date columns are expanded into
                           individual numeric columns

Common columns (uid, geometry, bbox, area_in_ha, id) are kept once.
Layer-specific columns are prefixed with short layer codes.
"""

import duckdb

INPUT_DIR = "parquet"
OUTPUT_STRUCT = "parquet/merged.parquet"
OUTPUT_FLAT = "parquet/merged_flat.parquet"

# (file_stem, prefix, columns to drop because they're common)
COMMON_COLS = {"uid", "geometry", "bbox", "area_in_ha", "id"}

LAYERS = [
    ("fake_aquifer_vector_godda_godda", "aq"),
    ("fake_godda_godda_cluster", "cl"),
    ("fake_deltaG_fortnight_godda_godda", "df"),
    ("fake_deltaG_well_depth_godda_godda", "dw"),
    ("fake_godda_godda_intensity", "ci"),
    ("fake_soge_vector_godda_godda", "sg"),
]

# Keys inside the JSON strings for deltaG layers
BALANCE_KEYS = ["DeltaG", "ET", "Precipitation", "RunOff", "G"]


def _read(con: duckdb.DuckDBPyConnection, stem: str):
    """Return a DuckDB relation for the given parquet file."""
    return con.sql(f"SELECT * FROM read_parquet('{INPUT_DIR}/{stem}.parquet')")


def _get_columns(con: duckdb.DuckDBPyConnection, stem: str) -> list[str]:
    """Return column names for a parquet file."""
    rows = con.execute(
        f"SELECT column_name FROM ("
        f"DESCRIBE SELECT * FROM "
        f"read_parquet('{INPUT_DIR}/{stem}.parquet'))"
    ).fetchall()
    return [r[0] for r in rows]


def _prefixed_selects(cols: list[str], prefix: str, alias: str) -> list[str]:
    """Build SELECT expressions with prefixed aliases.

    Common columns are excluded — they are taken from the
    base table only.
    """
    parts = []
    for col in cols:
        if col in COMMON_COLS:
            continue
        safe = f'"{col}"'
        target = f'"{prefix}_{col}"'
        parts.append(f"{alias}.{safe} AS {target}")
    return parts


def main() -> None:
    con = duckdb.connect()
    con.install_extension("spatial")
    con.load_extension("spatial")

    # --- Discover columns per layer ---
    layer_cols: dict[str, list[str]] = {}
    for stem, _ in LAYERS:
        layer_cols[stem] = _get_columns(con, stem)

    # --- Build the joined query with prefixed columns ---
    base_stem, base_prefix = LAYERS[0]
    base_alias = "t0"

    # Base table: keep common cols + prefixed layer cols
    base_cols = layer_cols[base_stem]
    selects = [f"{base_alias}.uid", f"{base_alias}.geometry", f"{base_alias}.bbox"]
    selects += _prefixed_selects(base_cols, base_prefix, base_alias)

    from_clause = f"read_parquet('{INPUT_DIR}/{base_stem}.parquet') AS {base_alias}"

    for i, (stem, prefix) in enumerate(LAYERS[1:], start=1):
        alias = f"t{i}"
        selects += _prefixed_selects(layer_cols[stem], prefix, alias)
        from_clause += (
            f" JOIN read_parquet('{INPUT_DIR}/{stem}.parquet') AS {alias} USING (uid)"
        )

    select_str = ",\n  ".join(selects)
    joined_sql = f"SELECT\n  {select_str}\nFROM {from_clause}"

    # --- Output 1: struct (JSON strings kept as-is) ---
    con.execute(f"""
        COPY ({joined_sql}) TO '{OUTPUT_STRUCT}' (FORMAT PARQUET);
    """)
    n1 = con.execute(
        f"SELECT count(*) FROM read_parquet('{OUTPUT_STRUCT}')"
    ).fetchone()[0]
    print(f"✓ {OUTPUT_STRUCT}  ({n1:,} rows)")

    # --- Output 2: flattened (JSON → individual columns) ---
    # Re-read the struct parquet so we can expand JSON columns
    struct_cols = _get_columns(con, "merged")
    flat_selects = []

    for col in struct_cols:
        # deltaG_fortnight date cols: df_YYYY-MM-DD
        # deltaG_well_depth year cols: dw_YYYY_YYYY
        is_df_date = col.startswith("df_20") and "-" in col
        is_dw_year = col.startswith("dw_20") and "_" in col[3:]

        if is_df_date or is_dw_year:
            safe = f'"{col}"'
            for key in BALANCE_KEYS:
                flat_selects.append(
                    f"CAST(json_extract_string({safe}, "
                    f"'$.{key}') AS DOUBLE) "
                    f'AS "{col}_{key}"'
                )
        else:
            flat_selects.append(f'"{col}"')

    flat_select_str = ",\n  ".join(flat_selects)
    flat_sql = f"SELECT\n  {flat_select_str}\nFROM read_parquet('{OUTPUT_STRUCT}')"

    con.execute(f"""
        COPY ({flat_sql}) TO '{OUTPUT_FLAT}' (FORMAT PARQUET);
    """)
    n2 = con.execute(f"SELECT count(*) FROM read_parquet('{OUTPUT_FLAT}')").fetchone()[
        0
    ]

    flat_col_count = len(_get_columns(con, "merged_flat"))
    print(f"✓ {OUTPUT_FLAT}  ({n2:,} rows, {flat_col_count} columns)")

    con.close()


if __name__ == "__main__":
    main()
