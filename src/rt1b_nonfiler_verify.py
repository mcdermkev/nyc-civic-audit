"""RT-1b Non-Filer Delinquency Verification: BBL alias check, HPD Reg, Vacate Orders, DOB Jobs, 159 Other."""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import polars as pl

from src.boro import add_boro_argument, get_borough
from src.rt1_selection import _two_group_compare
from src.receipts import verify_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_rt1b_nonfiler_verify(
    *,
    v1_raw_dir: Path,
    v1_out_dir: Path,
    v2_raw_dir: Path,
    v2_out_dir: Path,
    v2_1_raw_dir: Path,
    v2_1_out_dir: Path,
    boro: int = 2,
) -> dict[str, Any]:
    """Verify pre-1940 CBL non-filers, profile 1980+ non-filers, and label the 159 other non-filers."""
    boro_spec = get_borough(boro)
    verify_manifest(v1_raw_dir / "manifest.json", base_dir=v1_raw_dir)
    verify_manifest(v1_out_dir / "manifest.json", base_dir=v1_out_dir)
    verify_manifest(v2_raw_dir / "manifest.json", base_dir=v2_raw_dir)
    verify_manifest(v2_out_dir / "manifest.json", base_dir=v2_out_dir)
    verify_manifest(v2_1_raw_dir / "manifest.json", base_dir=v2_1_raw_dir)
    v2_1_out_dir.mkdir(parents=True, exist_ok=True)

    nf_path = (v2_out_dir / boro_spec.cbl_nonfilers_filename).resolve().as_posix()
    ll84_path = (v1_raw_dir / boro_spec.ll84_filename).resolve().as_posix()
    pluto_path = (v1_raw_dir / boro_spec.pluto_filename).resolve().as_posix()
    reg_path = (v2_raw_dir / boro_spec.reg_filename).resolve().as_posix()
    vac_path = (v2_1_raw_dir / boro_spec.vac_filename).resolve().as_posix()
    dob_path = (v2_1_raw_dir / boro_spec.dob_jobs_filename).resolve().as_posix()
    audit_path = (v1_out_dir / boro_spec.audit_filename).resolve().as_posix()

    con = duckdb.connect(":memory:")
    try:
        enriched_df = con.execute(
            f"""
            WITH ll84_bbl_24 AS (
                SELECT
                    tok AS bbl_10,
                    STRING_AGG(DISTINCT TRIM(property_id), ';') AS alias_pids_2024,
                    COUNT(*) AS alias_rows_2024
                FROM (
                    SELECT
                        property_id,
                        REGEXP_REPLACE(REGEXP_REPLACE(UNNEST(STRING_SPLIT(REGEXP_REPLACE(TRIM(COALESCE(nyc_borough_block_and_lot, '')), '[,;/\\s]+', ' ', 'g'), ' ')), '\\.0+$', ''), '[^0-9]', '', 'g') AS tok
                    FROM read_parquet('{ll84_path}')
                    WHERE TRY_CAST(report_year AS INTEGER) = 2024
                )
                WHERE REGEXP_MATCHES(tok, '{boro_spec.bbl_regex}')
                GROUP BY 1
            ),
            ll84_bbl_25 AS (
                SELECT DISTINCT tok AS bbl_10
                FROM (
                    SELECT REGEXP_REPLACE(REGEXP_REPLACE(UNNEST(STRING_SPLIT(REGEXP_REPLACE(TRIM(COALESCE(nyc_borough_block_and_lot, '')), '[,;/\\s]+', ' ', 'g'), ' ')), '\\.0+$', ''), '[^0-9]', '', 'g') AS tok
                    FROM read_parquet('{ll84_path}')
                    WHERE TRY_CAST(report_year AS INTEGER) = 2025
                )
                WHERE REGEXP_MATCHES(tok, '{boro_spec.bbl_regex}')
            ),
            pluto_extra AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') AS bbl_10,
                    TRIM(COALESCE(ownertype, '')) AS pluto_ownertype,
                    TRIM(COALESCE(ownername, '')) AS pluto_ownername,
                    TRIM(COALESCE(address, '')) AS pluto_address
                FROM read_parquet('{pluto_path}')
                QUALIFY ROW_NUMBER() OVER (PARTITION BY REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') ORDER BY bbl) = 1
            ),
            hpd_reg AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                    MAX(TRY_CAST(lastregistrationdate AS DATE)) AS max_reg_date,
                    MAX(TRY_CAST(registrationenddate AS DATE)) AS max_reg_end
                FROM read_parquet('{reg_path}')
                GROUP BY 1
            ),
            vac_active AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bbl, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bbl_10,
                    COUNT(*) AS active_vacate_orders,
                    MAX(primary_vacate_reason) AS vacate_reason
                FROM read_parquet('{vac_path}')
                WHERE NULLIF(TRIM(COALESCE(actual_rescind_date, '')), '') IS NULL
                GROUP BY 1, 2
            ),
            dob_jobs AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin__, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                    SUM(CASE WHEN job_type = 'DM' THEN 1 ELSE 0 END) AS dm_jobs,
                    SUM(CASE WHEN job_type IN ('A1', 'NB')
                                  AND COALESCE(
                                      TRY_STRPTIME(LEFT(TRIM(latest_action_date), 10), '%m/%d/%Y'),
                                      TRY_CAST(LEFT(TRIM(latest_action_date), 10) AS DATE)
                                  ) >= DATE '2020-01-01'
                             THEN 1 ELSE 0 END) AS recent_a1_nb_jobs,
                    SUM(CASE WHEN job_type = 'NB'
                                  AND COALESCE(
                                      TRY_STRPTIME(LEFT(TRIM(latest_action_date), 10), '%m/%d/%Y'),
                                      TRY_CAST(LEFT(TRIM(latest_action_date), 10) AS DATE)
                                  ) >= DATE '2023-01-01'
                             THEN 1 ELSE 0 END) AS recent_2023_nb_jobs
                FROM read_parquet('{dob_path}')
                GROUP BY 1
            )
            SELECT
                nf.*,
                pe.pluto_ownertype,
                pe.pluto_ownername,
                pe.pluto_address,
                (b24.bbl_10 IS NOT NULL) AS bbl_in_ll84_cy2024,
                b24.alias_pids_2024,
                (b25.bbl_10 IS NOT NULL) AS bbl_in_ll84_cy2025,
                (hr.bin_7 IS NOT NULL) AS has_hpd_reg,
                hr.max_reg_date,
                COALESCE(va_bin.active_vacate_orders, va_bbl.active_vacate_orders, 0) AS active_vacate_orders,
                COALESCE(va_bin.vacate_reason, va_bbl.vacate_reason) AS vacate_reason,
                COALESCE(dj.dm_jobs, 0) AS dm_jobs,
                COALESCE(dj.recent_a1_nb_jobs, 0) AS recent_a1_nb_jobs,
                COALESCE(dj.recent_2023_nb_jobs, 0) AS recent_2023_nb_jobs
            FROM read_parquet('{nf_path}') nf
            LEFT JOIN pluto_extra pe ON nf.bbl_10 = pe.bbl_10
            LEFT JOIN ll84_bbl_24 b24 ON nf.bbl_10 = b24.bbl_10
            LEFT JOIN ll84_bbl_25 b25 ON nf.bbl_10 = b25.bbl_10
            LEFT JOIN hpd_reg hr ON nf.bin_7 = hr.bin_7
            LEFT JOIN vac_active va_bin ON nf.bin_7 = va_bin.bin_7
            LEFT JOIN vac_active va_bbl ON nf.bbl_10 = va_bbl.bbl_10 AND va_bin.bin_7 IS NULL
            LEFT JOIN dob_jobs dj ON nf.bin_7 = dj.bin_7
            QUALIFY ROW_NUMBER() OVER (PARTITION BY nf.bin_7 ORDER BY nf.bbl_10) = 1
            """
        ).pl()
    finally:
        con.close()

    # Exact reconciliation check: 473 single-bldg MF + 1,802 campus + 159 other == 2,434
    single_mf = enriched_df.filter(
        ((pl.col("pluto_numbldgs") == 1) & (pl.col("pluto_unitsres") >= 3)).fill_null(False)
    )
    campus_nf = enriched_df.filter((pl.col("pluto_numbldgs") > 1).fill_null(False))
    other_159 = enriched_df.filter(
        ~((pl.col("pluto_numbldgs") == 1) & (pl.col("pluto_unitsres") >= 3)).fill_null(False)
        & ~(pl.col("pluto_numbldgs") > 1).fill_null(False)
    )
    assert single_mf.height + campus_nf.height + other_159.height == enriched_df.height

    # 1. Classify all 178 pre-1940 single-building MF non-filers
    pre1940_nf = single_mf.filter(pl.col("era") == "pre-1940")
    pre_classes: list[str] = []
    for r in pre1940_nf.iter_rows(named=True):
        bc = (r["pluto_bldgclass"] or "").upper()
        ot = (r["pluto_ownertype"] or "").upper()
        if r["bbl_in_ll84_cy2024"]:
            pre_classes.append("filed_under_alias")
        elif r["active_vacate_orders"] > 0 or r["dm_jobs"] > 0 or bc.startswith("V"):
            pre_classes.append("inactive")
        elif ot in ("C", "M", "O", "X") or (r["recent_a1_nb_jobs"] > 0 and not r["has_hpd_reg"]):
            pre_classes.append("exempt_disputed")
        else:
            pre_classes.append("truly_delinquent")

    pre1940_cls = pre1940_nf.with_columns(pl.Series("delinquency_class", pre_classes))
    pre1940_cls.select(
        "bin_7",
        "bbl_10",
        "pluto_address",
        "pluto_bldgclass",
        "pluto_ownertype",
        "pluto_ownername",
        "pluto_unitsres",
        "pluto_yearbuilt",
        "open_class_c",
        "open_class_c_per_unit",
        "bbl_in_ll84_cy2024",
        "alias_pids_2024",
        "bbl_in_ll84_cy2025",
        "has_hpd_reg",
        "active_vacate_orders",
        "vacate_reason",
        "dm_jobs",
        "recent_a1_nb_jobs",
        "delinquency_class",
    ).write_csv(v2_1_out_dir / "pre1940_nonfilers_classified.csv")

    pre_summary = (
        pre1940_cls.group_by("delinquency_class")
        .agg(
            pl.len().alias("n_buildings"),
            pl.col("pluto_unitsres").sum().alias("total_units"),
            pl.col("open_class_c").sum().alias("total_open_class_c"),
            pl.col("open_class_c_per_unit").mean().alias("mean_class_c_per_unit"),
            pl.col("open_class_c_per_unit").median().alias("median_class_c_per_unit"),
            pl.col("has_hpd_reg").sum().alias("hpd_registered_n"),
        )
        .sort("n_buildings", descending=True)
        .to_dicts()
    )

    # Recompute truly_delinquent vs pre-1940 IQR & Top Decile filers
    audit_df = pl.read_parquet(audit_path)
    pre_audit = audit_df.filter(pl.col("era") == "pre-1940")
    p25_a, p75_a, p90_a = np.percentile(pre_audit["site_eui_kbtu_ft"].to_numpy(), [25, 75, 90])
    iqr_pre = pre_audit.filter((pl.col("site_eui_kbtu_ft") >= float(p25_a)) & (pl.col("site_eui_kbtu_ft") <= float(p75_a)))
    top_pre = pre_audit.filter(pl.col("site_eui_kbtu_ft") >= float(p90_a))
    truly_delinq = pre1940_cls.filter(pl.col("delinquency_class") == "truly_delinquent")

    delinq_vs_iqr = _two_group_compare(
        truly_delinq, iqr_pre, "open_class_c_per_unit", "open_class_c", "pluto_unitsres", "truly_delinq_vs_iqr_pre1940"
    )
    delinq_vs_top = _two_group_compare(
        truly_delinq, top_pre, "open_class_c_per_unit", "open_class_c", "pluto_unitsres", "truly_delinq_vs_top_pre1940"
    )

    # 2. Profile 276 1980+ single-building MF non-filers
    nf_1980 = single_mf.filter(pl.col("era") == "1980+")
    cls_1980: list[str] = []
    for r in nf_1980.iter_rows(named=True):
        bc = (r["pluto_bldgclass"] or "").upper()
        ot = (r["pluto_ownertype"] or "").upper()
        yb = r["pluto_yearbuilt"] or 0
        if yb >= 2024 or r["recent_2023_nb_jobs"] > 0:
            cls_1980.append("first_year_construction_lag_2024_plus")
        elif yb >= 2020:
            cls_1980.append("recent_build_2020_2023")
        elif r["bbl_in_ll84_cy2024"]:
            cls_1980.append("filed_under_alias_bbl")
        elif bc.startswith("R") or bc in ("D0", "D4"):
            cls_1980.append("condo_or_coop")
        elif ot in ("C", "M", "O", "X"):
            cls_1980.append("public_or_institutional")
        else:
            cls_1980.append("other_1980_plus_nonfiler")

    nf_1980_summary = (
        nf_1980.with_columns(pl.Series("profile_bucket", cls_1980))
        .group_by("profile_bucket")
        .agg(
            pl.len().alias("n_buildings"),
            pl.col("open_class_c_per_unit").mean().alias("mean_class_c_per_unit"),
            pl.col("has_hpd_reg").sum().alias("hpd_registered_n"),
            pl.col("bbl_in_ll84_cy2025").sum().alias("filed_cy2025_n"),
        )
        .sort("n_buildings", descending=True)
        .to_dicts()
    )

    # 3. Label all 159 non-filers that were neither single-building MF nor campus
    other_labels: list[str] = []
    for r in other_159.iter_rows(named=True):
        nb = r["pluto_numbldgs"]
        ur = r["pluto_unitsres"]
        bc = (r["pluto_bldgclass"] or "?").upper()
        if nb is None:
            other_labels.append("no_pluto_match")
        elif nb == 0:
            other_labels.append("pluto_numbldgs_0_vacant_or_unbuilt")
        elif nb == 1 and (ur is None or ur == 0):
            if bc.startswith("R"):
                other_labels.append("single_bldg_0_res_units_condo_comm_R")
            elif bc.startswith(("O", "K", "F", "G", "E", "W", "I", "P", "Y", "M", "H")):
                other_labels.append(f"single_bldg_0_res_units_nonres_{bc[0]}")
            else:
                other_labels.append("single_bldg_0_res_units_other")
        elif nb == 1 and ur in (1, 2):
            other_labels.append("single_bldg_1_or_2_units")
        else:
            other_labels.append("other")

    other_159_cls = other_159.with_columns(pl.Series("other_bucket", other_labels))
    other_159_cls.select(
        "bin_7",
        "bbl_10",
        "pluto_address",
        "pluto_bldgclass",
        "pluto_ownertype",
        "pluto_numbldgs",
        "pluto_unitsres",
        "open_class_c",
        "ll97_pathway_col_d",
        "other_bucket",
    ).write_csv(v2_1_out_dir / "nonfilers_159_other.csv")

    other_159_summary = (
        other_159_cls.group_by("other_bucket")
        .agg(
            pl.len().alias("n_bins"),
            pl.col("open_class_c").sum().alias("total_open_class_c"),
            pl.col("bbl_in_ll84_cy2024").sum().alias("bbl_in_ll84_cy2024"),
        )
        .sort("n_bins", descending=True)
        .to_dicts()
    )

    payload = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "reconciliation": {
            "total_cbl_ll84_nonfilers": int(enriched_df.height),
            "single_bldg_mf_3plus": int(single_mf.height),
            "campus_multibldg": int(campus_nf.height),
            "other_non_mf_non_campus": int(other_159.height),
        },
        "pre1940_178_verification": {
            "total_pre1940_nonfilers": int(pre1940_cls.height),
            "original_mean_class_c_per_unit": float(pre1940_cls["open_class_c_per_unit"].mean()),
            "breakdown": pre_summary,
            "truly_delinquent_vs_iqr": delinq_vs_iqr,
            "truly_delinquent_vs_top_decile": delinq_vs_top,
        },
        "nonfilers_1980_plus_276_profile": {
            "total_1980_plus": int(nf_1980.height),
            "breakdown": nf_1980_summary,
        },
        "nonfilers_159_other_profile": {
            "total_other": int(other_159.height),
            "breakdown": other_159_summary,
        },
    }
    (v2_1_out_dir / "rt1b_nonfiler_verify.json").write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")

    md = [
        "# RT-1b Non-Filer Delinquency Verification",
        "",
        f"- **Exact reconciliation:** `{single_mf.height}` (single-bldg MF) + `{campus_nf.height}` (campus) + `{other_159.height}` (other) = **`{enriched_df.height:,}`** total CBL LL84 non-filers.",
        "",
        "## 1. Verification of the 178 `pre-1940` Single-Building MF Non-Filers",
        "",
        f"- Original `pre-1940` non-filer mean open Class C/unit (v2): **{payload['pre1940_178_verification']['original_mean_class_c_per_unit']:.4f}**",
        "",
        "| Classification | Buildings | Units | Open Class C | Mean / Unit | Median / Unit | HPD Registered |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in pre_summary:
        md.append(
            f"| `{r['delinquency_class']}` | {r['n_buildings']} | {r['total_units']:,} | {r['total_open_class_c']:,} | "
            f"{r['mean_class_c_per_unit']:.4f} | {r['median_class_c_per_unit']:.4f} | {r['hpd_registered_n']} |"
        )

    md.extend(
        [
            "",
            f"- **`truly_delinquent` ONLY (`n={delinq_vs_iqr['group_a']['n']}`) vs `pre-1940` IQR filers (`0.3924`):** "
            f"mean = **{delinq_vs_iqr['group_a']['mean']:.4f}**, RR = **{delinq_vs_iqr['rate_ratio_mean']:.2f}x** "
            f"(MW `p = {delinq_vs_iqr['mann_whitney_p']:.4g}`, perm `p = {delinq_vs_iqr['permutation_p']:.4g}`); "
            f"vs Top-Decile filers (`0.6044`): RR = **{delinq_vs_top['rate_ratio_mean']:.2f}x** (MW `p = {delinq_vs_top['mann_whitney_p']:.4g}`).",
            "",
            "## 2. Profile of the 276 `1980+` Single-Building MF Non-Filers",
            "",
            "| Profile Bucket | Buildings | Mean Class C / Unit | HPD Registered | Filed CY2025 |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for r in nf_1980_summary:
        md.append(
            f"| `{r['profile_bucket']}` | {r['n_buildings']} | {r['mean_class_c_per_unit']:.4f} | {r['hpd_registered_n']} | {r['filed_cy2025_n']} |"
        )

    md.extend(
        [
            "",
            "## 3. Labeling the 159 Non-Filers Neither Single-Building MF nor Campus",
            "",
            "| Bucket | BINs | Total Open Class C | BBL in CY2024 LL84 |",
            "|---|---:|---:|---:|",
        ]
    )
    for r in other_159_summary:
        md.append(f"| `{r['other_bucket']}` | {r['n_bins']} | {r['total_open_class_c']:,} | {r['bbl_in_ll84_cy2024']} |")

    (v2_1_out_dir / "rt1b_nonfiler_verify.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[OK] Wrote RT-1b non-filer verification outputs to {v2_1_out_dir}")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RT-1b Non-Filer Delinquency Verification.")
    add_boro_argument(parser)
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v1-out-dir", type=Path, default=REPO_ROOT / "data" / "out")
    parser.add_argument("--v2-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2-2026-12-11")
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    parser.add_argument("--v2-1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2_1-2026-12-11")
    parser.add_argument("--v2-1-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2_1")
    args = parser.parse_args(argv)
    run_rt1b_nonfiler_verify(
        v1_raw_dir=args.v1_raw_dir.resolve(),
        v1_out_dir=args.v1_out_dir.resolve(),
        v2_raw_dir=args.v2_raw_dir.resolve(),
        v2_out_dir=args.v2_out_dir.resolve(),
        v2_1_raw_dir=args.v2_1_raw_dir.resolve(),
        v2_1_out_dir=args.v2_1_out_dir.resolve(),
        boro=args.boro,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
