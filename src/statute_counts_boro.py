"""Borough-parameterized deterministic HMC statute counts (reuses frozen src/statute_classifier.py)."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import duckdb
import polars as pl

from src.boro import ALL_SENTINEL_BINS, add_boro_argument, get_borough
from src.receipts import verify_manifest
from src.statute_classifier import CATEGORIES, classify_hmc_violation

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_statute_counts_boro(
    *,
    v1_raw_dir: Path,
    v2_out_dir: Path,
    boro: int = 2,
) -> dict[str, Any]:
    """Classify all borough Class C violations and export BIN counts without touching blind gold set."""
    boro_spec = get_borough(boro)
    verify_manifest(v1_raw_dir / "manifest.json", base_dir=v1_raw_dir)
    v2_out_dir.mkdir(parents=True, exist_ok=True)
    hpd_path = (v1_raw_dir / boro_spec.hpd_filename).resolve().as_posix()

    con = duckdb.connect(":memory:")
    try:
        df = con.execute(
            f"""
            SELECT
                TRIM(violationid) AS violationid,
                REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bbl, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bbl_10,
                TRIM(COALESCE(ordernumber, '')) AS ordernumber,
                TRIM(COALESCE(inspectiondate, '')) AS inspectiondate,
                LOWER(TRIM(COALESCE(violationstatus, ''))) AS vstatus,
                UPPER(COALESCE(currentstatus, '')) LIKE '%NO ACCESS%' AS is_no_access,
                COALESCE(novdescription, '') AS novdescription
            FROM read_parquet('{hpd_path}')
            WHERE UPPER(TRIM(COALESCE(class, ''))) = 'C'
            """
        ).pl()
    finally:
        con.close()

    orders = df["ordernumber"].to_list()
    descs = df["novdescription"].to_list()

    primaries: list[str] = []
    matched_strs: list[str] = []
    multi_flags: list[bool] = []
    for o, d in zip(orders, descs):
        p, m, is_multi = classify_hmc_violation(o, d)
        primaries.append(p)
        matched_strs.append("|".join(m))
        multi_flags.append(is_multi)

    classified = df.with_columns(
        pl.Series("statute_category", primaries),
        pl.Series("matched_categories", matched_strs),
        pl.Series("is_multi_cause", multi_flags),
    )

    summary_df = (
        classified.group_by("statute_category")
        .agg(
            pl.len().alias("total_class_c"),
            (pl.col("vstatus") == "open").sum().alias("open_class_c"),
            ((pl.col("vstatus") == "open") & (~pl.col("is_no_access"))).sum().alias("open_active_class_c"),
            pl.col("is_multi_cause").sum().alias("multi_cause_count"),
        )
        .sort("total_class_c", descending=True)
    )
    summary_df.write_csv(v2_out_dir / "statute_classification_summary.csv")

    valid_open = classified.filter(
        (pl.col("vstatus") == "open")
        & pl.col("bin_7").str.contains(r"^[1-5][0-9]{6}$")
        & (~pl.col("bin_7").is_in(list(ALL_SENTINEL_BINS)))
    )
    pivoted = (
        valid_open.group_by(["bin_7", "statute_category"])
        .agg(pl.len().alias("cnt"))
        .pivot(on="statute_category", index="bin_7", values="cnt")
        .fill_null(0)
    )
    for cat in CATEGORIES:
        if cat not in pivoted.columns:
            pivoted = pivoted.with_columns(pl.lit(0).alias(cat))

    bin_counts = pivoted.select(
        "bin_7",
        *[pl.col(c).cast(pl.Int64).alias(f"open_c_{c}") for c in CATEGORIES],
        (pl.col("heating_hot_water") + pl.col("envelope_moisture_mold")).cast(pl.Int64).alias("open_class_c_thermal"),
        (pl.col("electrical_fire") + pl.col("pest_sanitation") + pl.col("lead_asbestos_structural"))
        .cast(pl.Int64)
        .alias("open_class_c_nonthermal"),
    )
    bin_counts.write_parquet(v2_out_dir / "bin_statute_counts.parquet", compression="zstd")

    print(
        f"[OK] Classified {classified.height:,} {boro_spec.name_title} Class C rows; "
        f"wrote bin_statute_counts.parquet ({bin_counts.height:,} BINs)"
    )
    return {
        "boro": boro_spec.code,
        "total_class_c": int(classified.height),
        "open_class_c_valid_bin": int(valid_open.height),
        "distinct_bins": int(bin_counts.height),
        "summary": summary_df.to_dicts(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Borough-parameterized deterministic HMC statute counts.")
    add_boro_argument(parser)
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    args = parser.parse_args(argv)
    run_statute_counts_boro(
        v1_raw_dir=args.v1_raw_dir.resolve(),
        v2_out_dir=args.v2_out_dir.resolve(),
        boro=args.boro,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
