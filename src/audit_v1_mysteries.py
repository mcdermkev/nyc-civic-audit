"""v1 Mystery Forensics: 227 duplicate_bin_in_ll84, 1,157 campus rows, and clarified 25% pivot decomposition."""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import polars as pl

from src.receipts import verify_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_v1_mysteries(
    *,
    v1_raw_dir: Path,
    v1_out_dir: Path,
    v2_out_dir: Path,
) -> dict[str, Any]:
    """Run read-only forensics on v1 outputs and raw Parquets -> data/out/v2/."""
    verify_manifest(v1_raw_dir / "manifest.json", base_dir=v1_raw_dir)
    verify_manifest(v1_out_dir / "manifest.json", base_dir=v1_out_dir)
    v2_out_dir.mkdir(parents=True, exist_ok=True)

    excl_path = (v1_out_dir / "exclusion_ledger.parquet").resolve().as_posix()
    audit_path = (v1_out_dir / "bronx_bin_audit.parquet").resolve().as_posix()
    campus_path = (v1_out_dir / "bronx_campus_ledger.parquet").resolve().as_posix()
    ll84_path = (v1_raw_dir / "ll84_bronx.parquet").resolve().as_posix()

    con = duckdb.connect(":memory:")
    try:
        # 1. Duplicate BIN forensics (227 duplicate_bin_in_ll84 rows + their kept included siblings)
        dup_rows_df = con.execute(
            f"""
            WITH dup_bins AS (
                SELECT DISTINCT bin_7
                FROM read_parquet('{excl_path}')
                WHERE exclusion_reason = 'duplicate_bin_in_ll84'
            ),
            raw_use AS (
                SELECT
                    TRIM(property_id) AS property_id,
                    TRIM(COALESCE(list_of_all_property_use, '')) AS list_of_all_property_use,
                    TRIM(COALESCE(metered_areas_energy, '')) AS metered_areas_energy
                FROM read_parquet('{ll84_path}')
                WHERE TRY_CAST(report_year AS INTEGER) = 2024
                QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(property_id) ORDER BY report_submission_date DESC NULLS LAST) = 1
            )
            SELECT
                e.bin_7,
                e.bbl_10,
                e.property_id,
                e.property_name,
                e.exclusion_reason,
                e.site_eui_kbtu_ft,
                e.effective_gfa_sqft,
                e.pluto_bldgarea,
                e.pluto_unitsres,
                e.report_submission_date,
                r.list_of_all_property_use,
                r.metered_areas_energy
            FROM read_parquet('{excl_path}') e
            JOIN dup_bins d ON e.bin_7 = d.bin_7
            LEFT JOIN raw_use r ON e.property_id = r.property_id
            WHERE e.exclusion_reason IN ('included', 'duplicate_bin_in_ll84')
            ORDER BY e.bin_7, (e.exclusion_reason = 'included') DESC, e.property_id
            """
        ).pl()

        # Classify each duplicate BIN group
        bin_groups: list[dict[str, Any]] = []
        for bin_val, grp in dup_rows_df.group_by("bin_7", maintain_order=True):
            b7 = bin_val[0] if isinstance(bin_val, tuple) else bin_val
            kept = grp.filter(pl.col("exclusion_reason") == "included")
            dups = grp.filter(pl.col("exclusion_reason") == "duplicate_bin_in_ll84")
            n_pids = grp["property_id"].n_unique()
            euis = grp["site_eui_kbtu_ft"].to_numpy()
            gfas = grp["effective_gfa_sqft"].to_numpy()
            eui_span = float(np.max(euis) - np.min(euis))
            min_eui = float(np.min(euis))
            rel_eui_diff = eui_span / min_eui if min_eui > 0 else 0.0
            max_gfa = float(np.max(gfas))
            min_gfa = float(np.min(gfas))
            rel_gfa_diff = (max_gfa - min_gfa) / min_gfa if min_gfa > 0 else 0.0
            n_uses = grp["list_of_all_property_use"].n_unique()

            if n_pids == 1:
                dup_class = "exact_duplicate_same_pid" if eui_span <= 0.01 else "amended_same_pid_diff_eui"
            elif eui_span <= 0.01:
                dup_class = "distinct_pid_identical_eui"
            elif rel_gfa_diff > 0.05 or n_uses > 1:
                dup_class = "distinct_pid_split_mixed_use_or_gfa"
            else:
                dup_class = "distinct_pid_diff_eui_same_gfa"

            bin_groups.append(
                {
                    "bin_7": b7,
                    "bbl_10": kept["bbl_10"][0] if kept.height > 0 else grp["bbl_10"][0],
                    "total_rows": int(grp.height),
                    "duplicate_rows": int(dups.height),
                    "distinct_property_ids": int(n_pids),
                    "dup_class": dup_class,
                    "kept_property_id": kept["property_id"][0] if kept.height > 0 else None,
                    "kept_site_eui": float(kept["site_eui_kbtu_ft"][0]) if kept.height > 0 else None,
                    "alt_site_eui_mean": float(dups["site_eui_kbtu_ft"].mean()) if dups.height > 0 else None,
                    "eui_abs_span": eui_span,
                    "eui_rel_diff": rel_eui_diff,
                    "gfa_rel_diff": rel_gfa_diff,
                }
            )

        dup_summary_df = pl.DataFrame(bin_groups)
        dup_summary_df.write_csv(v2_out_dir / "duplicate_bin_forensics.csv")

        dup_class_counts = (
            dup_summary_df.group_by("dup_class")
            .agg(
                pl.len().alias("bin_count"),
                pl.col("duplicate_rows").sum().alias("excluded_row_count"),
            )
            .sort("bin_count", descending=True)
            .to_dicts()
        )

        # Sensitivity check: kept vs alternate vs mean EUI on pre-1940 rate ratio
        audit_df = pl.read_parquet(audit_path)
        alt_map = {r["bin_7"]: r["alt_site_eui_mean"] for r in bin_groups if r["alt_site_eui_mean"] is not None}

        def _pre1940_rr(df_in: pl.DataFrame) -> dict[str, Any]:
            sub = df_in.filter(pl.col("era") == "pre-1940")
            p25, p75, p90 = np.percentile(sub["site_eui_kbtu_ft"].to_numpy(), [25, 75, 90])
            top = sub.filter(pl.col("site_eui_kbtu_ft") >= float(p90))
            iqr = sub.filter((pl.col("site_eui_kbtu_ft") >= float(p25)) & (pl.col("site_eui_kbtu_ft") <= float(p75)))
            top_m = float(top["open_class_c_per_unit"].mean())
            iqr_m = float(iqr["open_class_c_per_unit"].mean())
            return {"top_mean": top_m, "iqr_mean": iqr_m, "rate_ratio": top_m / iqr_m if iqr_m > 0 else None}

        rr_kept = _pre1940_rr(audit_df)
        audit_alt = audit_df.with_columns(
            pl.col("bin_7").replace_strict(alt_map, default=pl.col("site_eui_kbtu_ft")).alias("site_eui_kbtu_ft")
        )
        rr_alt = _pre1940_rr(audit_alt)
        audit_avg = audit_df.with_columns(
            ((pl.col("site_eui_kbtu_ft") + pl.col("bin_7").replace_strict(alt_map, default=pl.col("site_eui_kbtu_ft"))) / 2.0).alias(
                "site_eui_kbtu_ft"
            )
        )
        rr_avg = _pre1940_rr(audit_avg)

        # BBL/BIN borough mismatch audit
        bbl_bin_mismatches = con.execute(
            f"""
            SELECT property_id, bin_7, bbl_10, address_1, pluto_address, site_eui_kbtu_ft, open_class_c
            FROM read_parquet('{audit_path}')
            WHERE LEFT(bbl_10, 1) != LEFT(bin_7, 1)
            """
        ).fetchall()

        # 2. Campus ledger (1,157 rows) profile
        campus_profile_rows = con.execute(
            f"""
            WITH c AS (
                SELECT
                    *,
                    CASE
                        WHEN property_id = parent_property_id THEN 'campus_parent_self'
                        WHEN parent_property_id != '' AND NOT LOWER(parent_property_id) LIKE 'not applicable%' THEN 'campus_child_only'
                        WHEN flag_campus THEN 'll84_multi_bldg_only'
                        WHEN flag_multi_or_invalid_bin THEN 'multi_bin_string_only'
                        ELSE 'pluto_multi_building_lot_only'
                    END AS campus_type
                FROM read_parquet('{campus_path}')
            )
            SELECT
                campus_type,
                COUNT(*) AS row_count,
                ROUND(SUM(COALESCE(effective_gfa_sqft, 0)) / 1e6, 2) AS sum_gfa_msqft,
                SUM(CASE WHEN site_eui_kbtu_ft IS NULL THEN 1 ELSE 0 END) AS eui_null,
                SUM(CASE WHEN site_eui_kbtu_ft <= 0 THEN 1 ELSE 0 END) AS eui_le_0,
                SUM(CASE WHEN site_eui_kbtu_ft > 0 AND site_eui_kbtu_ft <= 500 THEN 1 ELSE 0 END) AS eui_0_to_500,
                SUM(CASE WHEN site_eui_kbtu_ft > 500 AND site_eui_kbtu_ft <= 1000 THEN 1 ELSE 0 END) AS eui_500_to_1000,
                SUM(CASE WHEN site_eui_kbtu_ft > 1000 THEN 1 ELSE 0 END) AS eui_gt_1000
            FROM c
            GROUP BY 1
            ORDER BY row_count DESC
            """
        ).pl()
        campus_profile_rows.write_csv(v2_out_dir / "campus_profile.csv")

        gfa_totals = con.execute(
            f"""
            WITH raw_mf AS (
                SELECT
                    property_id,
                    parent_property_id,
                    exclusion_reason,
                    COALESCE(effective_gfa_sqft, 0) AS gfa
                FROM read_parquet('{excl_path}')
            )
            SELECT
                SUM(gfa) AS total_raw_mf_gfa,
                SUM(CASE WHEN exclusion_reason IN ('campus_parent_or_child', 'multi_bin_string', 'pluto_multi_building_lot') THEN gfa ELSE 0 END) AS campus_ledger_raw_gfa,
                SUM(CASE WHEN exclusion_reason = 'included' THEN gfa ELSE 0 END) AS included_gfa,
                -- Deduplicated campus GFA: exclude campus children when their parent_property_id is also in raw_mf
                SUM(CASE
                    WHEN exclusion_reason IN ('campus_parent_or_child', 'multi_bin_string', 'pluto_multi_building_lot')
                         AND NOT (
                             parent_property_id != ''
                             AND NOT LOWER(parent_property_id) LIKE 'not applicable%'
                             AND property_id != parent_property_id
                             AND parent_property_id IN (SELECT property_id FROM raw_mf)
                         )
                    THEN gfa ELSE 0 END) AS campus_ledger_dedup_gfa
            FROM raw_mf
            """
        ).fetchone()

        # 3. Clarified 25% Pivot Decomposition
        pivot_decomp = con.execute(
            f"""
            WITH raw_pos AS (
                SELECT
                    *,
                    CASE
                        WHEN pluto_bldgarea IS NOT NULL AND pluto_bldgarea > 0 AND property_gfa_self_reported IS NOT NULL
                        THEN ABS(property_gfa_self_reported - pluto_bldgarea) / pluto_bldgarea
                        ELSE NULL
                    END AS gfa_rel_diff
                FROM read_parquet('{excl_path}')
                WHERE site_eui_kbtu_ft IS NOT NULL AND site_eui_kbtu_ft > 0
            ),
            p90 AS (
                SELECT QUANTILE_CONT(site_eui_kbtu_ft, 0.90) AS cutoff FROM raw_pos
            ),
            top_app AS (
                SELECT
                    r.*,
                    (r.exclusion_reason IN ('campus_parent_or_child', 'multi_bin_string', 'pluto_multi_building_lot')) AS is_structural_campus,
                    (r.site_eui_kbtu_ft > 1000) AS is_eui_gt_1000,
                    (r.site_eui_kbtu_ft > 500 AND r.site_eui_kbtu_ft <= 1000) AS is_eui_500_1000,
                    (r.gfa_rel_diff IS NOT NULL AND r.gfa_rel_diff > 0.15) AS is_gfa_mismatch_gt15
                FROM raw_pos r, p90
                WHERE r.site_eui_kbtu_ft >= p90.cutoff
            )
            SELECT
                COUNT(*) AS apparent_top_decile_n,
                SUM(CASE WHEN is_structural_campus THEN 1 ELSE 0 END) AS structural_campus_n,
                SUM(CASE WHEN is_eui_gt_1000 THEN 1 ELSE 0 END) AS eui_gt_1000_n,
                SUM(CASE WHEN is_eui_500_1000 THEN 1 ELSE 0 END) AS eui_500_1000_n,
                SUM(CASE WHEN is_gfa_mismatch_gt15 THEN 1 ELSE 0 END) AS gfa_mismatch_gt15_n,
                SUM(CASE WHEN NOT is_structural_campus AND (is_eui_gt_1000 OR is_eui_500_1000 OR is_gfa_mismatch_gt15) THEN 1 ELSE 0 END) AS non_campus_true_meter_or_gfa_defect_n,
                SUM(CASE WHEN is_structural_campus OR is_eui_gt_1000 THEN 1 ELSE 0 END) AS v1_strict_defect_n,
                SUM(CASE WHEN is_structural_campus OR is_eui_gt_1000 OR is_eui_500_1000 OR is_gfa_mismatch_gt15 THEN 1 ELSE 0 END) AS all_structural_or_meter_gfa_n,
                SUM(CASE WHEN NOT is_structural_campus THEN 1 ELSE 0 END) AS non_campus_top_decile_n
            FROM top_app
            """
        ).fetchone()
    finally:
        con.close()

    n_app, n_camp, n_gt1000, n_500_1000, n_gfa15, n_noncamp_defect, n_v1_strict, n_all_def, n_noncamp = pivot_decomp
    payload = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "duplicate_bin_forensics": {
            "duplicate_bins_n": int(dup_summary_df.height),
            "excluded_duplicate_rows_n": int(dup_summary_df["duplicate_rows"].sum()),
            "distinct_eui_gt_0_01_bins_n": int(dup_summary_df.filter(pl.col("eui_abs_span") > 0.01).height),
            "distinct_eui_gt_10pct_bins_n": int(dup_summary_df.filter(pl.col("eui_rel_diff") > 0.10).height),
            "median_abs_eui_span": float(dup_summary_df["eui_abs_span"].median()),
            "max_abs_eui_span": float(dup_summary_df["eui_abs_span"].max()),
            "classification_counts": dup_class_counts,
            "pre1940_sensitivity": {"kept": rr_kept, "alternate": rr_alt, "averaged": rr_avg},
        },
        "bbl_bin_borough_mismatches": [
            {
                "property_id": r[0],
                "bin_7": r[1],
                "bbl_10": r[2],
                "ll84_address": r[3],
                "pluto_address": r[4],
                "site_eui": r[5],
                "open_class_c": r[6],
            }
            for r in bbl_bin_mismatches
        ],
        "campus_profile": {
            "total_campus_ledger_rows": int(campus_profile_rows["row_count"].sum()),
            "breakdown": campus_profile_rows.to_dicts(),
            "total_raw_mf_gfa_sqft": float(gfa_totals[0]),
            "campus_ledger_raw_gfa_sqft": float(gfa_totals[1]),
            "included_gfa_sqft": float(gfa_totals[2]),
            "campus_ledger_dedup_gfa_sqft": float(gfa_totals[3]),
            "campus_share_of_raw_mf_gfa": float(gfa_totals[1] / gfa_totals[0]) if gfa_totals[0] else 0.0,
        },
        "clarified_pivot_audit": {
            "apparent_top_decile_n": int(n_app),
            "structural_campus_rollups_n": int(n_camp),
            "structural_campus_share": float(n_camp / n_app),
            "non_campus_top_decile_n": int(n_noncamp),
            "true_meter_eui_gt_1000_n": int(n_gt1000),
            "meter_anomaly_500_to_1000_n": int(n_500_1000),
            "gfa_discrepancy_gt_15pct_n": int(n_gfa15),
            "non_campus_true_meter_or_gfa_defect_n": int(n_noncamp_defect),
            "non_campus_true_defect_share_of_non_campus": float(n_noncamp_defect / n_noncamp) if n_noncamp else 0.0,
            "non_campus_true_defect_share_of_all_apparent": float(n_noncamp_defect / n_app),
            "v1_combined_strict_share": float(n_v1_strict / n_app),
            "combined_structural_plus_meter_gfa_share": float(n_all_def / n_app),
        },
    }

    (v2_out_dir / "v1_mysteries.json").write_text(json.dumps(payload, indent=2, default=float) + "\n", encoding="utf-8")

    md = [
        "# v1 Mystery Forensics Report (CY2024 Bronx)",
        "",
        "## 1. `duplicate_bin_in_ll84` Forensics (227 Excluded Rows across 225 BINs)",
        "",
        f"- Distinct BINs with >1 clean LL84 row: **{payload['duplicate_bin_forensics']['duplicate_bins_n']}** ({payload['duplicate_bin_forensics']['excluded_duplicate_rows_n']} excluded rows)",
        f"- BINs with Site EUI difference > 0.01: **{payload['duplicate_bin_forensics']['distinct_eui_gt_0_01_bins_n']}** | > 10% relative diff: **{payload['duplicate_bin_forensics']['distinct_eui_gt_10pct_bins_n']}**",
        f"- Median |Δ EUI|: **{payload['duplicate_bin_forensics']['median_abs_eui_span']:.2f}**, Max |Δ EUI|: **{payload['duplicate_bin_forensics']['max_abs_eui_span']:.2f}**",
        "",
        "| Classification | BINs | Excluded Rows |",
        "|---|---:|---:|",
    ]
    for c in dup_class_counts:
        md.append(f"| `{c['dup_class']}` | {c['bin_count']} | {c['excluded_row_count']} |")

    md.extend(
        [
            "",
            f"- **Pre-1940 Rate Ratio Sensitivity:** kept = **{rr_kept['rate_ratio']:.3f}x**, alternate = **{rr_alt['rate_ratio']:.3f}x**, averaged = **{rr_avg['rate_ratio']:.3f}x**",
            f"- **BBL/BIN Borough Mismatch Detected:** {len(bbl_bin_mismatches)} row(s) in v1 `bronx_bin_audit` (`property_id=9783302`, `101 Lincoln Ave`, Bronx BBL `2023160001` vs Brooklyn BIN `3256588`).",
            "",
            "## 2. Campus Ledger Profile (`bronx_campus_ledger.parquet`, 1,157 Rows)",
            "",
            f"- Campus ledger raw GFA: **{gfa_totals[1]/1e6:.2f}M sq ft** ({payload['campus_profile']['campus_share_of_raw_mf_gfa']:.1%} of {gfa_totals[0]/1e6:.2f}M raw MF GFA); deduplicated campus GFA (excluding child rows whose parent is present): **{gfa_totals[3]/1e6:.2f}M sq ft**",
            "",
            "| Campus Type | Rows | Sum GFA (M sq ft) | EUI NULL | EUI <= 0 | 0–500 | 500–1000 | > 1000 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in campus_profile_rows.to_dicts():
        md.append(
            f"| `{r['campus_type']}` | {r['row_count']} | {r['sum_gfa_msqft']} | {r['eui_null']} | "
            f"{r['eui_le_0']} | {r['eui_0_to_500']} | {r['eui_500_to_1000']} | {r['eui_gt_1000']} |"
        )

    cp = payload["clarified_pivot_audit"]
    md.extend(
        [
            "",
            "## 3. Clarified 25% Pivot Decomposition (424 Apparent Top-Decile Rows >= 120.00 kBtu/ft²)",
            "",
            f"- **Structural campus/multi-building rollups:** **{cp['structural_campus_rollups_n']} / {cp['apparent_top_decile_n']} ({cp['structural_campus_share']:.1%})**",
            f"- **Non-campus apparent top-decile rows:** **{cp['non_campus_top_decile_n']}**",
            f"  - True meter error (`EUI > 1000`): **{cp['true_meter_eui_gt_1000_n']}**",
            f"  - Meter anomaly (`500 < EUI <= 1000`): **{cp['meter_anomaly_500_to_1000_n']}**",
            f"  - GFA discrepancy (`|LL84_GFA - PLUTO.bldgarea| / PLUTO > 15%`): **{cp['gfa_discrepancy_gt_15pct_n']}**",
            f"  - Non-campus union of meter/GFA defects: **{cp['non_campus_true_meter_or_gfa_defect_n']} / {cp['non_campus_top_decile_n']} ({cp['non_campus_true_defect_share_of_non_campus']:.1%} of non-campus; {cp['non_campus_true_defect_share_of_all_apparent']:.1%} of all 424)**",
        ]
    )
    (v2_out_dir / "v1_mysteries.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[OK] Wrote v1_mysteries.json and v1_mysteries.md to {v2_out_dir}")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="v1 Mystery Forensics.")
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v1-out-dir", type=Path, default=REPO_ROOT / "data" / "out")
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    args = parser.parse_args(argv)
    run_v1_mysteries(
        v1_raw_dir=args.v1_raw_dir.resolve(),
        v1_out_dir=args.v1_out_dir.resolve(),
        v2_out_dir=args.v2_out_dir.resolve(),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
