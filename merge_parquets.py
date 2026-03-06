"""Merge all GeoParquet files on uid into four benchmark structures.

Outputs:
1. merged_flat.parquet          — all temporal JSON expanded into individual columns
2. merged_variable_row.parquet  — temporal data as MAP columns grouped by variable
3. merged_year_row.parquet      — temporal data as MAP columns grouped by time-period
4. merged_static.parquet )      — bifurcated: static-only columns
   merged_dynamic.parquet)      — bifurcated: dynamic/temporal columns (flat-expanded)

Common columns (uid, geometry, bbox, area_in_ha, id) are kept once.
Layer-specific columns are prefixed with short layer codes.
"""

import re

import duckdb

INPUT_DIR = "parquet"
OUTPUT_FLAT = "parquet/merged_flat.parquet"
OUTPUT_VARIABLE_ROW = "parquet/merged_variable_row.parquet"
OUTPUT_YEAR_ROW = "parquet/merged_year_row.parquet"
OUTPUT_STATIC = "parquet/merged_static.parquet"
OUTPUT_DYNAMIC = "parquet/merged_dynamic.parquet"

# Intermediate struct output (JSON strings kept as-is)
OUTPUT_STRUCT = "parquet/merged.parquet"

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

# Intensity metric suffixes (per-year columns)
INTENSITY_METRICS = [
    "cropping_intensity",
    "doubly_cropped_area",
    "single_cropped_area",
    "single_kharif_cropped_area",
    "single_non_kharif_cropped_area",
    "triply_cropped_area",
]

# Static layers — these layers have NO temporal data
STATIC_LAYER_PREFIXES = {"aq", "cl", "sg"}

# Regex patterns for identifying temporal columns in the struct output
RE_DF_DATE = re.compile(r"^df_(\d{4}-\d{2}-\d{2})$")          # df_2017-07-01
RE_DW_YEAR = re.compile(r"^dw_(\d{4}_\d{4})$")                # dw_2017_2018
RE_CI_YEAR_METRIC = re.compile(                                 # ci_cropping_intensity_2017
    r"^ci_(" + "|".join(INTENSITY_METRICS) + r")_(\d{4})$"
)
RE_DW_NET = re.compile(r"^dw_(Net\d{4}_\d{2})$")              # dw_Net2017_22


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


def _build_joined_sql(
    con: duckdb.DuckDBPyConnection,
    layer_cols: dict[str, list[str]],
) -> str:
    """Build the SQL that JOINs all layers on uid and prefixes columns."""
    base_stem, base_prefix = LAYERS[0]
    base_alias = "t0"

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
    return f"SELECT\n  {select_str}\nFROM {from_clause}"


def _classify_columns(struct_cols: list[str]):
    """Classify struct-output columns into static vs temporal categories.

    Returns:
        static_cols:  list of column names that are non-temporal
        df_dates:     sorted list of fortnightly date strings
        dw_years:     sorted list of annual year strings (e.g. '2017_2018')
        dw_nets:      list of Net column names (e.g. 'dw_Net2017_22')
        ci_years:     sorted list of intensity year strings (e.g. '2017')
    """
    static_cols = []
    df_dates = set()
    dw_years = set()
    dw_nets = []
    ci_years = set()

    for col in struct_cols:
        m_df = RE_DF_DATE.match(col)
        m_dw = RE_DW_YEAR.match(col)
        m_ci = RE_CI_YEAR_METRIC.match(col)
        m_net = RE_DW_NET.match(col)

        if m_df:
            df_dates.add(m_df.group(1))
        elif m_dw:
            dw_years.add(m_dw.group(1))
        elif m_net:
            dw_nets.append(col)
        elif m_ci:
            ci_years.add(m_ci.group(2))
        else:
            static_cols.append(col)

    return (
        static_cols,
        sorted(df_dates),
        sorted(dw_years),
        dw_nets,
        sorted(ci_years),
    )


# ──────────────────────────────────────────────────────────────────────
# Structure 1: Flat — expand JSON temporal columns into individual cols
# ──────────────────────────────────────────────────────────────────────
def _write_flat(con: duckdb.DuckDBPyConnection, struct_cols: list[str]) -> None:
    """Structure 1: fully flat output — JSON date columns expanded."""
    flat_selects = []
    for col in struct_cols:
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

    flat_sql = (
        f"SELECT\n  {','.join(flat_selects)}\n"
        f"FROM read_parquet('{OUTPUT_STRUCT}')"
    )
    con.execute(f"COPY ({flat_sql}) TO '{OUTPUT_FLAT}' (FORMAT PARQUET);")

    n = con.execute(
        f"SELECT count(*) FROM read_parquet('{OUTPUT_FLAT}')"
    ).fetchone()[0]
    ncols = len(
        con.execute(
            f"SELECT column_name FROM "
            f"(DESCRIBE SELECT * FROM read_parquet('{OUTPUT_FLAT}'))"
        ).fetchall()
    )
    print(f"✓ {OUTPUT_FLAT}  ({n:,} rows, {ncols} columns)")


# ──────────────────────────────────────────────────────────────────────
# Structure 2: Variable-Row — MAP columns grouped by variable
# ──────────────────────────────────────────────────────────────────────
def _build_map_expr(keys: list[str], vals: list[str], alias: str) -> str:
    """Build a DuckDB MAP([keys], [vals]) AS alias expression."""
    keys_str = ", ".join(keys)
    vals_str = ", ".join(vals)
    return f'MAP([{keys_str}], [{vals_str}]) AS "{alias}"'


def _write_variable_row(
    con: duckdb.DuckDBPyConnection,
    struct_cols: list[str],
    static_cols: list[str],
    df_dates: list[str],
    dw_years: list[str],
    dw_nets: list[str],
    ci_years: list[str],
) -> None:
    """Structure 2: temporal data as MAP columns grouped by variable."""
    selects = [f'"{c}"' for c in static_cols]

    # --- deltaG_fortnight: one MAP per balance key ---
    for key in BALANCE_KEYS:
        map_keys = [f"'{d}'" for d in df_dates]
        map_vals = [
            f"""CAST(json_extract_string("df_{d}", '$.{key}') AS DOUBLE)"""
            for d in df_dates
        ]
        selects.append(_build_map_expr(map_keys, map_vals, f"df_{key}"))

    # --- deltaG_well_depth: one MAP per balance key ---
    for key in BALANCE_KEYS:
        map_keys = [f"'{y}'" for y in dw_years]
        map_vals = [
            f"""CAST(json_extract_string("dw_{y}", '$.{key}') AS DOUBLE)"""
            for y in dw_years
        ]
        selects.append(_build_map_expr(map_keys, map_vals, f"dw_{key}"))

    # --- deltaG_well_depth Net columns (already scalar) ---
    for net_col in dw_nets:
        selects.append(f'"{net_col}"')

    # --- intensity: one MAP per metric ---
    for metric in INTENSITY_METRICS:
        map_keys = [f"'{y}'" for y in ci_years]
        map_vals = [f'"ci_{metric}_{y}"' for y in ci_years]
        selects.append(_build_map_expr(map_keys, map_vals, f"ci_{metric}"))

    # Keep other ci_ scalar columns (sum, total_cropable, id)
    for col in struct_cols:
        if col.startswith("ci_") and not RE_CI_YEAR_METRIC.match(col):
            selects.append(f'"{col}"')

    sql = (
        f"SELECT\n  {','.join(selects)}\n"
        f"FROM read_parquet('{OUTPUT_STRUCT}')"
    )
    con.execute(f"COPY ({sql}) TO '{OUTPUT_VARIABLE_ROW}' (FORMAT PARQUET);")

    n = con.execute(
        f"SELECT count(*) FROM read_parquet('{OUTPUT_VARIABLE_ROW}')"
    ).fetchone()[0]
    ncols = len(
        con.execute(
            f"SELECT column_name FROM "
            f"(DESCRIBE SELECT * FROM read_parquet('{OUTPUT_VARIABLE_ROW}'))"
        ).fetchall()
    )
    print(f"✓ {OUTPUT_VARIABLE_ROW}  ({n:,} rows, {ncols} columns)")


# ──────────────────────────────────────────────────────────────────────
# Structure 3: Year-Row — MAP columns grouped by time-period
# ──────────────────────────────────────────────────────────────────────
def _write_year_row(
    con: duckdb.DuckDBPyConnection,
    struct_cols: list[str],
    static_cols: list[str],
    df_dates: list[str],
    dw_years: list[str],
    dw_nets: list[str],
    ci_years: list[str],
) -> None:
    """Structure 3: temporal data as MAP columns grouped by time-period."""
    selects = [f'"{c}"' for c in static_cols]

    # --- deltaG_fortnight: one MAP per date, keys = balance variables ---
    balance_keys_sql = [f"'{key}'" for key in BALANCE_KEYS]
    for d in df_dates:
        map_vals = [
            f"""CAST(json_extract_string("df_{d}", '$.{key}') AS DOUBLE)"""
            for key in BALANCE_KEYS
        ]
        selects.append(_build_map_expr(balance_keys_sql, map_vals, f"df_{d}"))

    # --- deltaG_well_depth: one MAP per year, keys = balance variables ---
    for y in dw_years:
        map_vals = [
            f"""CAST(json_extract_string("dw_{y}", '$.{key}') AS DOUBLE)"""
            for key in BALANCE_KEYS
        ]
        selects.append(_build_map_expr(balance_keys_sql, map_vals, f"dw_{y}"))

    # --- deltaG_well_depth Net columns ---
    for net_col in dw_nets:
        selects.append(f'"{net_col}"')

    # --- intensity: one MAP per year, keys = metric names ---
    metric_keys_sql = [f"'{m}'" for m in INTENSITY_METRICS]
    for y in ci_years:
        map_vals = [f'"ci_{m}_{y}"' for m in INTENSITY_METRICS]
        selects.append(_build_map_expr(metric_keys_sql, map_vals, f"ci_{y}"))

    # Keep other ci_ scalar columns
    for col in struct_cols:
        if col.startswith("ci_") and not RE_CI_YEAR_METRIC.match(col):
            selects.append(f'"{col}"')

    sql = (
        f"SELECT\n  {','.join(selects)}\n"
        f"FROM read_parquet('{OUTPUT_STRUCT}')"
    )
    con.execute(f"COPY ({sql}) TO '{OUTPUT_YEAR_ROW}' (FORMAT PARQUET);")

    n = con.execute(
        f"SELECT count(*) FROM read_parquet('{OUTPUT_YEAR_ROW}')"
    ).fetchone()[0]
    ncols = len(
        con.execute(
            f"SELECT column_name FROM "
            f"(DESCRIBE SELECT * FROM read_parquet('{OUTPUT_YEAR_ROW}'))"
        ).fetchall()
    )
    print(f"✓ {OUTPUT_YEAR_ROW}  ({n:,} rows, {ncols} columns)")


# ──────────────────────────────────────────────────────────────────────
# Structure 4: Bifurcated — static file + dynamic file
# ──────────────────────────────────────────────────────────────────────
def _write_bifurcated(
    con: duckdb.DuckDBPyConnection,
    struct_cols: list[str],
    static_cols: list[str],
) -> None:
    """Structure 4: split into static (geometry + static layers) and dynamic."""
    # -- Static file: uid, geometry, bbox, area_in_ha + all aq_/cl_/sg_ columns --
    static_selects = []
    for col in static_cols:
        # Include uid, geometry, bbox, and columns from static layers
        if col in ("uid", "geometry", "bbox"):
            static_selects.append(f'"{col}"')
        elif any(col.startswith(f"{p}_") for p in STATIC_LAYER_PREFIXES):
            static_selects.append(f'"{col}"')
        elif col == "aq_area_in_ha":
            # Keep area_in_ha from first layer as the canonical one
            static_selects.append(f'"{col}" AS "area_in_ha"')

    # Ensure area_in_ha is present (fallback)
    static_col_names = [s.split(" AS ")[-1].strip('"') for s in static_selects]
    if "area_in_ha" not in static_col_names:
        # Find any area_in_ha column
        for col in struct_cols:
            if col.endswith("area_in_ha"):
                static_selects.append(f'"{col}" AS "area_in_ha"')
                break

    static_sql = (
        f"SELECT\n  {','.join(static_selects)}\n"
        f"FROM read_parquet('{OUTPUT_STRUCT}')"
    )
    con.execute(f"COPY ({static_sql}) TO '{OUTPUT_STATIC}' (FORMAT PARQUET);")

    n_s = con.execute(
        f"SELECT count(*) FROM read_parquet('{OUTPUT_STATIC}')"
    ).fetchone()[0]
    ncols_s = len(
        con.execute(
            f"SELECT column_name FROM "
            f"(DESCRIBE SELECT * FROM read_parquet('{OUTPUT_STATIC}'))"
        ).fetchall()
    )
    print(f"✓ {OUTPUT_STATIC}  ({n_s:,} rows, {ncols_s} columns)")

    # -- Dynamic file: uid + all temporal/dynamic columns (flat-expanded) --
    # Re-read from the flat output and drop static-only columns
    flat_cols = [
        r[0]
        for r in con.execute(
            f"SELECT column_name FROM "
            f"(DESCRIBE SELECT * FROM read_parquet('{OUTPUT_FLAT}'))"
        ).fetchall()
    ]

    dynamic_selects = ['"uid"']
    for col in flat_cols:
        if col in ("uid", "geometry", "bbox"):
            continue
        # Skip pure static-layer columns
        if any(col.startswith(f"{p}_") for p in STATIC_LAYER_PREFIXES):
            continue
        dynamic_selects.append(f'"{col}"')

    dynamic_sql = (
        f"SELECT\n  {','.join(dynamic_selects)}\n"
        f"FROM read_parquet('{OUTPUT_FLAT}')"
    )
    con.execute(f"COPY ({dynamic_sql}) TO '{OUTPUT_DYNAMIC}' (FORMAT PARQUET);")

    n_d = con.execute(
        f"SELECT count(*) FROM read_parquet('{OUTPUT_DYNAMIC}')"
    ).fetchone()[0]
    ncols_d = len(
        con.execute(
            f"SELECT column_name FROM "
            f"(DESCRIBE SELECT * FROM read_parquet('{OUTPUT_DYNAMIC}'))"
        ).fetchall()
    )
    print(f"✓ {OUTPUT_DYNAMIC}  ({n_d:,} rows, {ncols_d} columns)")


# ──────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────
def main() -> None:
    con = duckdb.connect()
    con.install_extension("spatial")
    con.load_extension("spatial")

    # --- Discover columns per layer ---
    layer_cols: dict[str, list[str]] = {}
    for stem, _ in LAYERS:
        layer_cols[stem] = _get_columns(con, stem)

    # --- Build the joined query and write intermediate struct output ---
    joined_sql = _build_joined_sql(con, layer_cols)
    con.execute(f"""
        COPY ({joined_sql}) TO '{OUTPUT_STRUCT}' (FORMAT PARQUET);
    """)
    n = con.execute(
        f"SELECT count(*) FROM read_parquet('{OUTPUT_STRUCT}')"
    ).fetchone()[0]
    print(f"✓ {OUTPUT_STRUCT}  ({n:,} rows) — intermediate struct")

    # --- Classify columns ---
    struct_cols = _get_columns(con, "merged")
    static_cols, df_dates, dw_years, dw_nets, ci_years = _classify_columns(
        struct_cols
    )

    # --- Structure 1: Flat ---
    print("\n── Structure 1: Flat ──")
    _write_flat(con, struct_cols)

    # --- Structure 2: Variable-Row ---
    print("\n── Structure 2: Variable-Row ──")
    _write_variable_row(
        con, struct_cols, static_cols, df_dates, dw_years, dw_nets, ci_years
    )

    # --- Structure 3: Year-Row ---
    print("\n── Structure 3: Year-Row ──")
    _write_year_row(
        con, struct_cols, static_cols, df_dates, dw_years, dw_nets, ci_years
    )

    # --- Structure 4: Bifurcated ---
    print("\n── Structure 4: Bifurcated Flat ──")
    _write_bifurcated(con, struct_cols, static_cols)

    print("\n✅ All four structures generated successfully!")
    con.close()


if __name__ == "__main__":
    main()
