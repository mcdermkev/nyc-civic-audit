"""RT-3b Electric Metering Subset & Non-Thermal Hazard Composition."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import polars as pl

from src.boro import add_boro_argument, get_borough
from src.receipts import verify_manifest
from src.rt3_physics import _compare_top_vs_iqr
from src.statute_classifier import classify_hmc_violation

REPO_ROOT = Path(__file__).resolve().parent.parent

NONTHERMAL_BUCKETS = ("lead", "pest", "plaster_ceiling", "doors", "other_non_thermal")


def classify_nonthermal_subbucket(ordernumber: str | None, novdescription: str | None) -> str | None:
    """Return mutually exclusive non-thermal sub-bucket, or None if violation is thermal."""
    primary, _, _ = classify_hmc_violation(ordernumber, novdescription)
    if primary in ("heating_hot_water", "envelope_moisture_mold", "other_ambiguous"):
        return None

    ord_c = (ordernumber or "").strip()
    desc = novdescription or ""
    if ord_c in ("616", "617", "624", "625", "555") or re.search(
        r"27-2056|27-2013|LEAD-?BASED\s+PAINT|PEELING\s+LEAD", desc, re.IGNORECASE
    ):
        return "lead"
    if ord_c in ("567", "568", "569", "570", "571", "572") or re.search(
        r"27-2017\.4|27-201[89]|27-202[0-2]|ROACH|COCKROACH|MICE|MOUSE|RATS?\b|VERMIN|INFESTATION|BEDBUG",
        desc,
        re.IGNORECASE,
    ):
        return "pest"
    if ord_c in ("508", "502") or re.search(
        r"PLASTER|CEILING|ROTTED\s+WOOD|DEFECTIVE\s+WALL|WOOD\s+FLOOR", desc, re.IGNORECASE
    ):
        return "plaster_ceiling"
    if ord_c in ("530", "501", "526") or re.search(
        r"SELF-?CLOSING|BULKHEAD\s+DOOR|ENTRANCE\s+DOOR|LOCK\s+SET", desc, re.IGNORECASE
    ):
        return "doors"
    return "other_non_thermal"


def run_rt3b_electric_subset(
    *,
    v1_raw_dir: Path,
    v1_out_dir: Path,
    v2_out_dir: Path,
    v2_1_out_dir: Path,
    boro: int = 2,
) -> dict[str, Any]:
    """Enumerate electric meter fields, run whole-building electric subset, and decompose non-thermal Class C."""
    boro_spec = get_borough(boro)
    verify_manifest(v1_raw_dir / "manifest.json", base_dir=v1_raw_dir)
    verify_manifest(v1_out_dir / "manifest.json", base_dir=v1_out_dir)
    verify_manifest(v2_out_dir / "manifest.json", base_dir=v2_out_dir)
    v2_1_out_dir.mkdir(parents=True, exist_ok=True)

    ll84_path = (v1_raw_dir / boro_spec.ll84_filename).resolve().as_posix()
    hpd_path = (v1_raw_dir / boro_spec.hpd_filename).resolve().as_posix()
    phys_path = (v2_out_dir / "rt3_building_physics.parquet").resolve().as_posix()

    con = duckdb.connect(":memory:")
    try:
        # 1. Zero-assumption enumeration of electric/energy metered-area fields across all 3,324 audit BINs
        enum_df = con.execute(
            f"""
            SELECT
                COALESCE(NULLIF(TRIM(l.metered_areas_energy), ''), '<NULL>') AS metered_areas_energy,
                COALESCE(NULLIF(TRIM(l.estimated_data_flag), ''), '<NULL>') AS estimated_data_flag_elec,
                CASE
                    WHEN TRY_CAST(NULLIF(NULLIF(TRIM(l.aggregate_meter_s_electric_number_of_individual_meters_included), ''), 'Not Available') AS INTEGER) >= 2 THEN 'agg_ge_2'
                    WHEN TRY_CAST(NULLIF(NULLIF(TRIM(l.aggregate_meter_s_electric_number_of_individual_meters_included), ''), 'Not Available') AS INTEGER) = 1 THEN 'agg_eq_1'
                    ELSE 'agg_null_or_0'
                END AS agg_elec_meters_bucket,
                COALESCE(NULLIF(TRIM(l.alert_energy_meter_has_less), ''), '<NULL>') AS alert_lt_12m,
                COALESCE(NULLIF(TRIM(l.alert_energy_meter_has_gaps), ''), '<NULL>') AS alert_gaps,
                COALESCE(NULLIF(TRIM(l.alert_energy_no_meters), ''), '<NULL>') AS alert_no_meters,
                COUNT(*) AS n_buildings,
                ROUND(MEDIAN(p.electric_eui_2024), 2) AS median_electric_eui
            FROM read_parquet('{phys_path}') p
            JOIN read_parquet('{ll84_path}') l
              ON p.property_id = TRIM(l.property_id) AND TRY_CAST(l.report_year AS INTEGER) = 2024
            GROUP BY 1, 2, 3, 4, 5, 6
            ORDER BY n_buildings DESC
            """
        ).pl()
        enum_df.write_csv(v2_1_out_dir / "ll84_electric_meter_enum.csv")

        elec_df = con.execute(
            f"""
            SELECT
                p.bin_7,
                p.era,
                p.pluto_unitsres,
                p.thermal_eui_2024,
                p.electric_eui_2024,
                p.open_class_c,
                p.open_class_c_per_unit,
                COALESCE(NULLIF(TRIM(l.metered_areas_energy), ''), '<NULL>') AS metered_areas_energy,
                COALESCE(NULLIF(TRIM(l.estimated_data_flag), ''), '<NULL>') AS estimated_data_flag_elec,
                TRY_CAST(NULLIF(NULLIF(TRIM(l.aggregate_meter_s_electric_number_of_individual_meters_included), ''), 'Not Available') AS INTEGER) AS agg_elec_meters,
                COALESCE(NULLIF(TRIM(l.alert_energy_meter_has_less), ''), '<NULL>') AS alert_lt_12m,
                COALESCE(NULLIF(TRIM(l.alert_energy_meter_has_gaps), ''), '<NULL>') AS alert_gaps,
                COALESCE(NULLIF(TRIM(l.alert_energy_no_meters), ''), '<NULL>') AS alert_no_meters
            FROM read_parquet('{phys_path}') p
            JOIN read_parquet('{ll84_path}') l
              ON p.property_id = TRIM(l.property_id) AND TRY_CAST(l.report_year AS INTEGER) = 2024
            """
        ).pl()

        # Pre-1940 open Class C violations for non-thermal decomposition
        pre_viol_df = con.execute(
            f"""
            SELECT
                REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(h.bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                TRIM(COALESCE(h.ordernumber, '')) AS ordernumber,
                COALESCE(h.novdescription, '') AS novdescription
            FROM read_parquet('{hpd_path}') h
            JOIN read_parquet('{phys_path}') p
              ON REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(h.bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') = p.bin_7
            WHERE p.era = 'pre-1940'
              AND UPPER(TRIM(COALESCE(h.class, ''))) = 'C'
              AND LOWER(TRIM(COALESCE(h.violationstatus, ''))) = 'open'
            """
        ).pl()
    finally:
        con.close()

    # 2. Whole-building electricity subsets
    strict_mask = (
        (pl.col("metered_areas_energy") == "Whole Property")
        & (pl.col("electric_eui_2024") > 0)
        & (pl.col("estimated_data_flag_elec") == "No")
        & (pl.col("alert_lt_12m") == "Ok")
        & (pl.col("alert_gaps") == "Ok")
        & (pl.col("alert_no_meters") == "Ok")
    )
    incl_est_mask = (
        (pl.col("metered_areas_energy") == "Whole Property")
        & (pl.col("electric_eui_2024") > 0)
        & (pl.col("alert_lt_12m") == "Ok")
        & (pl.col("alert_gaps") == "Ok")
        & (pl.col("alert_no_meters") == "Ok")
    )
    agg_ge2_mask = strict_mask & (pl.col("agg_elec_meters") >= 2)

    subsets = [
        ("full_sample", elec_df),
        ("whole_bldg_incl_estimated", elec_df.filter(incl_est_mask)),
        ("whole_bldg_elec_strict", elec_df.filter(strict_mask)),
        ("whole_bldg_agg_meter_ge2", elec_df.filter(agg_ge2_mask)),
    ]
    elec_comparisons: list[dict[str, Any]] = []
    for s_name, s_df in subsets:
        elec_comparisons.append(
            {
                "subset": s_name,
                "n_all": int(s_df.height),
                "n_pre1940": int(s_df.filter(pl.col("era") == "pre-1940").height),
                "all_eras": _compare_top_vs_iqr(s_df, "electric_eui_2024", "open_class_c_per_unit", f"{s_name}_all"),
                "pre1940": _compare_top_vs_iqr(
                    s_df.filter(pl.col("era") == "pre-1940"), "electric_eui_2024", "open_class_c_per_unit", f"{s_name}_pre1940"
                ),
            }
        )

    # 3. Non-thermal Class C decomposition for pre-1940
    subbuckets = [
        classify_nonthermal_subbucket(o, d)
        for o, d in zip(pre_viol_df["ordernumber"].to_list(), pre_viol_df["novdescription"].to_list())
    ]
    nontherm_viols = pre_viol_df.with_columns(pl.Series("subbucket", subbuckets)).filter(pl.col("subbucket").is_not_null())

    other_top_orders = (
        nontherm_viols.filter(pl.col("subbucket") == "other_non_thermal")
        .group_by("ordernumber")
        .agg(pl.len().alias("n"))
        .sort("n", descending=True)
        .head(6)
        .to_dicts()
    )

    piv = (
        nontherm_viols.group_by(["bin_7", "subbucket"])
        .agg(pl.len().alias("cnt"))
        .pivot(on="subbucket", index="bin_7", values="cnt")
        .fill_null(0)
    )
    for b in NONTHERMAL_BUCKETS:
        if b not in piv.columns:
            piv = piv.with_columns(pl.lit(0).alias(b))

    pre_phys = (
        elec_df.filter((pl.col("era") == "pre-1940") & pl.col("thermal_eui_2024").is_not_null())
        .join(piv, on="bin_7", how="left")
        .with_columns([pl.col(b).fill_null(0).cast(pl.Int64) for b in NONTHERMAL_BUCKETS])
        .with_columns(
            [
                (pl.col(b).cast(pl.Float64) / pl.col("pluto_unitsres")).alias(f"{b}_per_unit")
                for b in NONTHERMAL_BUCKETS
            ]
        )
    )

    decomp_rows: list[dict[str, Any]] = []
    for b in NONTHERMAL_BUCKETS:
        cmp_res = _compare_top_vs_iqr(pre_phys, "thermal_eui_2024", f"{b}_per_unit", f"pre1940_thermal_vs_{b}")
        decomp_rows.append(
            {
                "bucket": b,
                "total_open_class_c": int(pre_phys[b].sum()),
                "top_mean_per_unit": cmp_res.get("top_mean"),
                "iqr_mean_per_unit": cmp_res.get("iqr_mean"),
                "top_median_per_unit": cmp_res.get("top_median"),
                "iqr_median_per_unit": cmp_res.get("iqr_median"),
                "rate_ratio_mean": cmp_res.get("rate_ratio_mean"),
                "mann_whitney_p": cmp_res.get("mann_whitney_p"),
                "permutation_p": cmp_res.get("permutation_p"),
            }
        )
    pl.DataFrame(decomp_rows).write_csv(v2_1_out_dir / "rt3b_nonthermal_decomp.csv")

    payload = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "meter_enum_total_buildings": int(enum_df["n_buildings"].sum()),
        "meter_enumeration": enum_df.to_dicts(),
        "whole_building_rule": (
            "metered_areas_energy == 'Whole Property' AND electric_eui_2024 > 0 "
            "AND estimated_data_flag_elec == 'No' AND alert_lt_12m == 'Ok' "
            "AND alert_gaps == 'Ok' AND alert_no_meters == 'Ok'"
        ),
        "electric_subset_comparisons": elec_comparisons,
        "nonthermal_decomposition_pre1940": {
            "total_nonthermal_open_class_c": int(sum(r["total_open_class_c"] for r in decomp_rows)),
            "buckets": decomp_rows,
            "top_orders_in_other_non_thermal": other_top_orders,
        },
    }
    (v2_1_out_dir / "rt3b_electric_subset.json").write_text(json.dumps(payload, indent=2, default=float) + "\n", encoding="utf-8")

    md = [
        "# RT-3b Electric Metering Subset & Non-Thermal Hazard Composition",
        "",
        "## 1. Zero-Assumption Enumeration of LL84 Electric/Energy Meter Fields (N = 3,324 Audit BINs)",
        "",
        "| `metered_areas_energy` | `estimated_data_flag` | `agg_elec_meters` | `<12m` | `gaps` | `no_meters` | Buildings | Median Elec EUI |",
        "|---|---|---|---|---|---|---:|---:|",
    ]
    for r in enum_df.to_dicts():
        md.append(
            f"| `{r['metered_areas_energy']}` | `{r['estimated_data_flag_elec']}` | `{r['agg_elec_meters_bucket']}` | "
            f"`{r['alert_lt_12m']}` | `{r['alert_gaps']}` | `{r['alert_no_meters']}` | {r['n_buildings']:,} | {r['median_electric_eui']} |"
        )

    md.extend(
        [
            "",
            "## 2. Whole-Building Electricity Subset Rule (Stated Before Results)",
            "",
            f"- **Primary verified whole-building rule (`whole_bldg_elec_strict`):** `{payload['whole_building_rule']}`",
            "",
            "| Subset | Era | N Total | Top Mean / Unit | IQR Mean / Unit | Rate Ratio | MW p | Perm p (10k) |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for c in elec_comparisons:
        for era_k in ("all_eras", "pre1940"):
            r = c[era_k]
            n_tot = c["n_all"] if era_k == "all_eras" else c["n_pre1940"]
            if r.get("insufficient_n"):
                md.append(f"| `{c['subset']}` | `{era_k}` | {n_tot} | insufficient N | — | — | — | — |")
            else:
                rr = f"{r['rate_ratio_mean']:.2f}x" if r.get("rate_ratio_mean") else "N/A"
                md.append(
                    f"| `{c['subset']}` | `{era_k}` | {n_tot} | "
                    f"{r['top_mean']:.4f} | {r['iqr_mean']:.4f} | {rr} | {r['mann_whitney_p']:.4g} | {r['permutation_p']:.4g} |"
                )

    md.extend(
        [
            "",
            "## 3. Non-Thermal Open Class C Decomposition (`pre-1940`, Top-Decile Thermal EUI vs. IQR)",
            "",
            "| Non-Thermal Bucket | Total Open Class C | Top-Thermal Mean / Unit | IQR Mean / Unit | Rate Ratio | MW p | Perm p (10k) |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in decomp_rows:
        rr = f"{r['rate_ratio_mean']:.2f}x" if r.get("rate_ratio_mean") else "N/A"
        md.append(
            f"| `{r['bucket']}` | {r['total_open_class_c']:,} | {r['top_mean_per_unit']:.4f} | {r['iqr_mean_per_unit']:.4f} | "
            f"{rr} | {r['mann_whitney_p']:.4g} | {r['permutation_p']:.4g} |"
        )

    (v2_1_out_dir / "rt3b_electric_subset.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[OK] Wrote RT-3b electric & non-thermal decomposition outputs to {v2_1_out_dir}")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RT-3b Electric Metering Subset & Non-Thermal Decomposition.")
    add_boro_argument(parser)
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v1-out-dir", type=Path, default=REPO_ROOT / "data" / "out")
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    parser.add_argument("--v2-1-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2_1")
    args = parser.parse_args(argv)
    run_rt3b_electric_subset(
        v1_raw_dir=args.v1_raw_dir.resolve(),
        v1_out_dir=args.v1_out_dir.resolve(),
        v2_out_dir=args.v2_out_dir.resolve(),
        v2_1_out_dir=args.v2_1_out_dir.resolve(),
        boro=args.boro,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
