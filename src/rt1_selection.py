"""RT-1 Selection Bias: DOB CBL 2026 LL84 non-filer audit + HPD Complaint Yield (ygpa-z7cr)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import polars as pl
from scipy.stats import mannwhitneyu

from src.boro import add_boro_argument, get_borough
from src.build_audit import N_PERMUTATIONS, RNG_SEED, _permutation_pvalue_two_sided
from src.receipts import verify_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _two_group_compare(
    grp_a: pl.DataFrame,
    grp_b: pl.DataFrame,
    outcome_col: str,
    count_col: str,
    unit_col: str | None,
    label: str,
) -> dict[str, Any]:
    a = grp_a.filter(pl.col(outcome_col).is_not_null())
    b = grp_b.filter(pl.col(outcome_col).is_not_null())
    if a.height < 2 or b.height < 2:
        return {"label": label, "insufficient_n": True, "n_a": int(a.height), "n_b": int(b.height)}

    xa = a[outcome_col].to_numpy()
    xb = b[outcome_col].to_numpy()
    a_p25, a_med, a_p75 = np.percentile(xa, [25, 50, 75])
    b_p25, b_med, b_p75 = np.percentile(xb, [25, 50, 75])
    mw = mannwhitneyu(xa, xb, alternative="two-sided")
    perm_p = _permutation_pvalue_two_sided(xa, xb, n_perm=N_PERMUTATIONS, seed=RNG_SEED)

    a_mean = float(np.mean(xa))
    b_mean = float(np.mean(xb))
    res: dict[str, Any] = {
        "label": label,
        "insufficient_n": False,
        "group_a": {
            "n": int(a.height),
            "median": float(a_med),
            "iqr": float(a_p75 - a_p25),
            "mean": a_mean,
            "total_events": int(a[count_col].sum()) if count_col in a.columns else None,
            "total_units": int(a[unit_col].sum()) if unit_col and unit_col in a.columns else None,
        },
        "group_b": {
            "n": int(b.height),
            "median": float(b_med),
            "iqr": float(b_p75 - b_p25),
            "mean": b_mean,
            "total_events": int(b[count_col].sum()) if count_col in b.columns else None,
            "total_units": int(b[unit_col].sum()) if unit_col and unit_col in b.columns else None,
        },
        "rate_ratio_mean": float(a_mean / b_mean) if b_mean > 0 else None,
        "mann_whitney_u": float(mw.statistic),
        "mann_whitney_p": float(mw.pvalue),
        "permutation_p": float(perm_p),
    }
    return res


def run_rt1_selection(
    *,
    v1_raw_dir: Path,
    v1_out_dir: Path,
    v2_raw_dir: Path,
    v2_out_dir: Path,
    boro: int = 2,
) -> dict[str, Any]:
    """Execute RT-1 non-filer audit and HPD complaint-yield control."""
    boro_spec = get_borough(boro)
    verify_manifest(v1_raw_dir / "manifest.json", base_dir=v1_raw_dir)
    verify_manifest(v1_out_dir / "manifest.json", base_dir=v1_out_dir)
    verify_manifest(v2_raw_dir / "manifest.json", base_dir=v2_raw_dir)
    v2_out_dir.mkdir(parents=True, exist_ok=True)

    cbl_file = v2_raw_dir / "dob_cbl_2026.parquet"
    if not cbl_file.is_file():
        print(f"BLOCKED_MISSING_CBL: {cbl_file} is missing", file=sys.stderr)
        raise SystemExit(2)

    cbl_path = cbl_file.resolve().as_posix()
    ll84_path = (v1_raw_dir / boro_spec.ll84_filename).resolve().as_posix()
    hpd_path = (v1_raw_dir / boro_spec.hpd_filename).resolve().as_posix()
    pluto_path = (v1_raw_dir / boro_spec.pluto_filename).resolve().as_posix()
    audit_path = (v1_out_dir / boro_spec.audit_filename).resolve().as_posix()
    reg_path = (v2_raw_dir / boro_spec.reg_filename).resolve().as_posix()
    comp_path = (v2_raw_dir / boro_spec.comp_filename).resolve().as_posix()

    con = duckdb.connect(":memory:")
    try:
        # --- PART A: CBL 2026 Non-Filer Audit ---
        cbl_joined = con.execute(
            f"""
            WITH cbl_bx AS (
                SELECT
                    bin_7,
                    bbl_10,
                    ll97_pathway_col_c,
                    ll97_pathway_col_d,
                    ll84_coverage_col_e,
                    ll84_coverage_col_f
                FROM read_parquet('{cbl_path}')
                WHERE bin_7 LIKE '{boro_spec.bin_like}'
                  AND UPPER(TRIM(COALESCE(ll84_coverage_col_e, ''))) = 'Y'
                QUALIFY ROW_NUMBER() OVER (PARTITION BY bin_7 ORDER BY bbl_10 NULLS LAST) = 1
            ),
            ll84_filed_bins AS (
                SELECT DISTINCT tok AS bin_7
                FROM (
                    SELECT UNNEST(STRING_SPLIT(REGEXP_REPLACE(TRIM(COALESCE(nyc_building_identification, '')), '[,;/\\s]+', ' ', 'g'), ' ')) AS tok
                    FROM read_parquet('{ll84_path}')
                    WHERE TRY_CAST(report_year AS INTEGER) = 2024
                )
                WHERE REGEXP_MATCHES(tok, '{boro_spec.bin_regex}')
                  AND tok NOT IN {boro_spec.sentinel_bins_sql}
            ),
            pluto AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') AS bbl_10,
                    TRIM(bldgclass) AS pluto_bldgclass,
                    TRY_CAST(numbldgs AS INTEGER) AS pluto_numbldgs,
                    TRY_CAST(unitsres AS INTEGER) AS pluto_unitsres,
                    TRY_CAST(yearbuilt AS INTEGER) AS pluto_yearbuilt,
                    TRY_CAST(bldgarea AS DOUBLE) AS pluto_bldgarea
                FROM read_parquet('{pluto_path}')
                QUALIFY ROW_NUMBER() OVER (PARTITION BY REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') ORDER BY bbl) = 1
            ),
            hpd_c AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                    SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C' AND LOWER(TRIM(COALESCE(violationstatus, ''))) = 'open' THEN 1 ELSE 0 END) AS open_class_c,
                    SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C' AND LOWER(TRIM(COALESCE(violationstatus, ''))) = 'open' AND NOT (UPPER(COALESCE(currentstatus, '')) LIKE '%NO ACCESS%') THEN 1 ELSE 0 END) AS open_active_class_c
                FROM read_parquet('{hpd_path}')
                GROUP BY 1
            )
            SELECT
                c.bin_7,
                c.bbl_10,
                c.ll97_pathway_col_c,
                c.ll97_pathway_col_d,
                c.ll84_coverage_col_e,
                c.ll84_coverage_col_f,
                (f.bin_7 IS NOT NULL) AS filed_ll84_cy2024,
                p.pluto_bldgclass,
                p.pluto_numbldgs,
                p.pluto_unitsres,
                p.pluto_yearbuilt,
                p.pluto_bldgarea,
                CASE
                    WHEN p.pluto_yearbuilt IS NOT NULL AND p.pluto_yearbuilt > 0 AND p.pluto_yearbuilt < 1940 THEN 'pre-1940'
                    WHEN p.pluto_yearbuilt BETWEEN 1940 AND 1979 THEN '1940-1979'
                    WHEN p.pluto_yearbuilt >= 1980 THEN '1980+'
                    ELSE 'unknown'
                END AS era,
                COALESCE(h.open_class_c, 0) AS open_class_c,
                COALESCE(h.open_active_class_c, 0) AS open_active_class_c,
                CASE WHEN p.pluto_unitsres > 0 THEN COALESCE(h.open_class_c, 0)::DOUBLE / p.pluto_unitsres ELSE NULL END AS open_class_c_per_unit
            FROM cbl_bx c
            LEFT JOIN ll84_filed_bins f ON c.bin_7 = f.bin_7
            LEFT JOIN pluto p ON c.bbl_10 = p.bbl_10
            LEFT JOIN hpd_c h ON c.bin_7 = h.bin_7
            """
        ).pl()

        nonfilers_df = cbl_joined.filter(~pl.col("filed_ll84_cy2024"))
        nonfilers_df.write_parquet(v2_out_dir / boro_spec.cbl_nonfilers_filename, compression="zstd")

        # Single-building residential CBL non-filers vs v1 clean filers (Top Decile vs IQR)
        audit_df = pl.read_parquet(audit_path)
        p25_eui, p75_eui, p90_eui = np.percentile(audit_df["site_eui_kbtu_ft"].to_numpy(), [25, 75, 90])
        top_filers = audit_df.filter(pl.col("site_eui_kbtu_ft") >= float(p90_eui))
        iqr_filers = audit_df.filter(
            (pl.col("site_eui_kbtu_ft") >= float(p25_eui)) & (pl.col("site_eui_kbtu_ft") <= float(p75_eui))
        )

        nf_single_res = nonfilers_df.filter((pl.col("pluto_numbldgs") == 1) & (pl.col("pluto_unitsres") > 0))
        nf_single_mf = nf_single_res.filter(pl.col("pluto_unitsres") >= 3)
        nf_campus = nonfilers_df.filter(pl.col("pluto_numbldgs") > 1)

        nonfiler_comparisons: list[dict[str, Any]] = []
        for era_lbl in ("all_eras", "pre-1940", "1940-1979", "1980+"):
            nf_sub = nf_single_mf if era_lbl == "all_eras" else nf_single_mf.filter(pl.col("era") == era_lbl)
            top_sub = top_filers if era_lbl == "all_eras" else top_filers.filter(pl.col("era") == era_lbl)
            iqr_sub = iqr_filers if era_lbl == "all_eras" else iqr_filers.filter(pl.col("era") == era_lbl)
            nonfiler_comparisons.append(
                {
                    "era": era_lbl,
                    "nonfiler_vs_iqr": _two_group_compare(
                        nf_sub, iqr_sub, "open_class_c_per_unit", "open_class_c", "pluto_unitsres", f"nonfiler_vs_iqr_{era_lbl}"
                    ),
                    "nonfiler_vs_top_decile": _two_group_compare(
                        nf_sub, top_sub, "open_class_c_per_unit", "open_class_c", "pluto_unitsres", f"nonfiler_vs_top_{era_lbl}"
                    ),
                }
            )

        # --- PART B: Step 0 Complaint Status Matrix & Verified 1:1 building_id -> BIN ---
        status_matrix = con.execute(
            f"""
            SELECT
                COALESCE(NULLIF(TRIM(complaint_status), ''), '<NULL>') AS complaint_status,
                COALESCE(NULLIF(TRIM(problem_status), ''), '<NULL>') AS problem_status,
                COALESCE(NULLIF(TRIM(problem_duplicate_flag), ''), '<NULL>') AS problem_duplicate_flag,
                COALESCE(NULLIF(TRIM(status_description), ''), '<NULL>') AS status_description,
                COUNT(*) AS row_count
            FROM read_parquet('{comp_path}')
            GROUP BY 1, 2, 3, 4
            ORDER BY row_count DESC
            """
        ).pl()
        status_matrix.write_csv(v2_out_dir / "complaint_status_matrix.csv")

        # Verified 1:1 building_id -> bin_7 map from tesw-yqqr + hpd_bronx
        conflicts_df = con.execute(
            f"""
            WITH pairs AS (
                SELECT DISTINCT
                    TRIM(buildingid) AS building_id,
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7
                FROM read_parquet('{reg_path}')
                WHERE NULLIF(TRIM(buildingid), '') IS NOT NULL
                UNION
                SELECT DISTINCT
                    TRIM(buildingid) AS building_id,
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7
                FROM read_parquet('{hpd_path}')
                WHERE NULLIF(TRIM(buildingid), '') IS NOT NULL
            ),
            valid_pairs AS (
                SELECT building_id, bin_7
                FROM pairs
                WHERE REGEXP_MATCHES(bin_7, '^[1-5][0-9]{{6}}$')
                  AND bin_7 NOT IN ('1000000','2000000','3000000','4000000','5000000','2999999','3999999')
            )
            SELECT building_id, COUNT(*) AS n_bins, STRING_AGG(bin_7, ', ' ORDER BY bin_7) AS bins
            FROM valid_pairs
            GROUP BY 1
            HAVING COUNT(*) > 1
            ORDER BY n_bins DESC, building_id
            """
        ).pl()
        conflicts_df.write_csv(v2_out_dir / "building_id_bin_conflicts.csv")

        con.execute(
            f"""
            CREATE OR REPLACE TEMP TABLE bid_to_bin_1to1 AS
            WITH pairs AS (
                SELECT DISTINCT
                    TRIM(buildingid) AS building_id,
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7
                FROM read_parquet('{reg_path}')
                WHERE NULLIF(TRIM(buildingid), '') IS NOT NULL
                UNION
                SELECT DISTINCT
                    TRIM(buildingid) AS building_id,
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7
                FROM read_parquet('{hpd_path}')
                WHERE NULLIF(TRIM(buildingid), '') IS NOT NULL
            ),
            valid_pairs AS (
                SELECT building_id, bin_7
                FROM pairs
                WHERE REGEXP_MATCHES(bin_7, '^[1-5][0-9]{{6}}$')
                  AND bin_7 NOT IN ('1000000','2000000','3000000','4000000','5000000','2999999','3999999')
            )
            SELECT building_id, ANY_VALUE(bin_7) AS bin_7
            FROM valid_pairs
            GROUP BY building_id
            HAVING COUNT(*) = 1
            """
        )
        map_check = con.execute("SELECT COUNT(*), COUNT(DISTINCT building_id) FROM bid_to_bin_1to1").fetchone()
        assert map_check[0] == map_check[1], "Fail-closed: 1:1 building_id -> BIN map is not unique!"

        comp_stats = con.execute(
            f"""
            WITH raw_c AS (
                SELECT
                    TRIM(complaint_id) AS complaint_id,
                    TRIM(problem_id) AS problem_id,
                    TRIM(building_id) AS building_id,
                    UPPER(TRIM(COALESCE(major_category, ''))) AS major_category,
                    UPPER(TRIM(COALESCE(problem_duplicate_flag, ''))) AS dup_flag,
                    UPPER(TRIM(COALESCE(problem_status, ''))) AS p_status,
                    UPPER(TRIM(COALESCE(complaint_status, ''))) AS c_status,
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS comp_bin
                FROM read_parquet('{comp_path}')
            ),
            mapped AS (
                SELECT
                    r.*,
                    m.bin_7 AS mapped_bin_7,
                    (r.dup_flag = 'Y' OR r.p_status LIKE '%DUP%' OR r.c_status LIKE '%DUP%') AS is_duplicate
                FROM raw_c r
                LEFT JOIN bid_to_bin_1to1 m ON r.building_id = m.building_id
            )
            SELECT
                COUNT(*) AS total_problem_rows,
                SUM(CASE WHEN is_duplicate THEN 1 ELSE 0 END) AS duplicate_excluded_rows,
                SUM(CASE WHEN mapped_bin_7 IS NOT NULL THEN 1 ELSE 0 END) AS mapped_rows,
                SUM(CASE WHEN mapped_bin_7 IS NOT NULL AND REGEXP_MATCHES(comp_bin, '^[1-5][0-9]{{6}}$') AND mapped_bin_7 = comp_bin THEN 1 ELSE 0 END) AS bin_agreement_rows,
                SUM(CASE WHEN mapped_bin_7 IS NOT NULL AND REGEXP_MATCHES(comp_bin, '^[1-5][0-9]{{6}}$') THEN 1 ELSE 0 END) AS both_have_bin_rows
            FROM mapped
            """
        ).fetchone()

        yield_df = con.execute(
            f"""
            WITH comp_agg AS (
                SELECT
                    m.bin_7,
                    COUNT(DISTINCT c.complaint_id) AS n_complaints_raw,
                    COUNT(DISTINCT c.problem_id) AS n_problems_raw,
                    COUNT(DISTINCT CASE WHEN NOT (
                        UPPER(TRIM(COALESCE(c.problem_duplicate_flag, ''))) = 'Y'
                        OR UPPER(TRIM(COALESCE(c.problem_status, ''))) LIKE '%DUP%'
                        OR UPPER(TRIM(COALESCE(c.complaint_status, ''))) LIKE '%DUP%'
                    ) THEN c.complaint_id END) AS n_complaints,
                    COUNT(DISTINCT CASE WHEN NOT (
                        UPPER(TRIM(COALESCE(c.problem_duplicate_flag, ''))) = 'Y'
                        OR UPPER(TRIM(COALESCE(c.problem_status, ''))) LIKE '%DUP%'
                        OR UPPER(TRIM(COALESCE(c.complaint_status, ''))) LIKE '%DUP%'
                    ) THEN c.problem_id END) AS n_problems,
                    COUNT(DISTINCT CASE WHEN NOT (
                        UPPER(TRIM(COALESCE(c.problem_duplicate_flag, ''))) = 'Y'
                        OR UPPER(TRIM(COALESCE(c.problem_status, ''))) LIKE '%DUP%'
                        OR UPPER(TRIM(COALESCE(c.complaint_status, ''))) LIKE '%DUP%'
                    ) AND UPPER(TRIM(COALESCE(c.major_category, ''))) LIKE '%HEAT%' THEN c.problem_id END) AS n_heat_problems
                FROM read_parquet('{comp_path}') c
                JOIN bid_to_bin_1to1 m ON TRIM(c.building_id) = m.building_id
                GROUP BY m.bin_7
            )
            SELECT
                a.property_id,
                a.report_year,
                a.bin_7,
                a.bbl_10,
                a.era,
                a.pluto_unitsres,
                a.site_eui_kbtu_ft,
                a.open_class_c,
                a.open_active_class_c,
                a.open_class_c_per_unit,
                COALESCE(ca.n_complaints_raw, 0) AS n_complaints_raw,
                COALESCE(ca.n_problems_raw, 0) AS n_problems_raw,
                COALESCE(ca.n_complaints, 0) AS n_complaints,
                COALESCE(ca.n_problems, 0) AS n_problems,
                COALESCE(ca.n_heat_problems, 0) AS n_heat_problems,
                (a.open_class_c = 0 AND COALESCE(ca.n_complaints, 0) = 0) AS is_unobserved,
                CASE WHEN COALESCE(ca.n_complaints, 0) > 0 THEN a.open_class_c::DOUBLE / ca.n_complaints ELSE NULL END AS class_c_per_complaint,
                CASE WHEN COALESCE(ca.n_problems, 0) > 0 THEN a.open_class_c::DOUBLE / ca.n_problems ELSE NULL END AS class_c_per_problem
            FROM read_parquet('{audit_path}') a
            LEFT JOIN comp_agg ca ON a.bin_7 = ca.bin_7
            """
        ).pl()
        yield_df.write_parquet(v2_out_dir / "bin_complaint_yield.parquet", compression="zstd")
    finally:
        con.close()

    # Yield comparisons (Top Decile EUI vs IQR Peers)
    y_p25, y_p75, y_p90 = np.percentile(yield_df["site_eui_kbtu_ft"].to_numpy(), [25, 75, 90])
    yield_comparisons: list[dict[str, Any]] = []
    for era_lbl in ("all_eras", "pre-1940", "1940-1979", "1980+"):
        sub = yield_df if era_lbl == "all_eras" else yield_df.filter(pl.col("era") == era_lbl)
        top_s = sub.filter(pl.col("site_eui_kbtu_ft") >= float(y_p90))
        iqr_s = sub.filter((pl.col("site_eui_kbtu_ft") >= float(y_p25)) & (pl.col("site_eui_kbtu_ft") <= float(y_p75)))
        yield_comparisons.append(
            {
                "era": era_lbl,
                "unobserved_top_n": int(top_s.filter(pl.col("is_unobserved")).height),
                "unobserved_iqr_n": int(iqr_s.filter(pl.col("is_unobserved")).height),
                "class_c_per_complaint": _two_group_compare(
                    top_s, iqr_s, "class_c_per_complaint", "open_class_c", "n_complaints", f"yield_complaint_{era_lbl}"
                ),
                "class_c_per_problem": _two_group_compare(
                    top_s, iqr_s, "class_c_per_problem", "open_class_c", "n_problems", f"yield_problem_{era_lbl}"
                ),
                "open_class_c_per_unit_excl_unobserved": _two_group_compare(
                    top_s.filter(~pl.col("is_unobserved")),
                    iqr_s.filter(~pl.col("is_unobserved")),
                    "open_class_c_per_unit",
                    "open_class_c",
                    "pluto_unitsres",
                    f"excl_unobserved_{era_lbl}",
                ),
            }
        )

    payload = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "cbl_nonfiler_audit": {
            "bronx_cbl_ll84_covered_bins": int(cbl_joined.height),
            "filed_cy2024_bins": int(cbl_joined.filter(pl.col("filed_ll84_cy2024")).height),
            "nonfiler_total_bins": int(nonfilers_df.height),
            "nonfiler_single_bldg_res_bins": int(nf_single_res.height),
            "nonfiler_single_bldg_mf_3plus_bins": int(nf_single_mf.height),
            "nonfiler_campus_multibldg_bins": int(nf_campus.height),
            "nonfiler_campus_total_open_class_c": int(nf_campus["open_class_c"].sum()),
            "comparisons_single_bldg_mf": nonfiler_comparisons,
        },
        "complaint_yield_audit": {
            "total_bronx_problem_rows": int(comp_stats[0]),
            "duplicate_excluded_rows": int(comp_stats[1]),
            "mapped_problem_rows": int(comp_stats[2]),
            "building_id_bin_conflicts_quarantined": int(conflicts_df.height),
            "active_1to1_building_ids": int(map_check[0]),
            "bin_agreement_rate_vs_ygpa_bin": float(comp_stats[3] / comp_stats[4]) if comp_stats[4] else None,
            "audit_buildings_unobserved_n": int(yield_df.filter(pl.col("is_unobserved")).height),
            "comparisons": yield_comparisons,
        },
    }

    (v2_out_dir / "rt1_selection.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    md = [
        "# RT-1 Selection Bias Report — Non-Filers & Complaint Yield",
        "",
        "## 1. DOB CBL 2026 LL84-Covered Non-Filer Audit (Bronx)",
        "",
        f"- Bronx CBL 2026 LL84-covered BINs (`Col E = 'Y'`): **{cbl_joined.height:,}**",
        f"- Filed in CY2024 LL84 (single or multi-BIN): **{payload['cbl_nonfiler_audit']['filed_cy2024_bins']:,}** | Non-filers: **{nonfilers_df.height:,}**",
        f"- Non-filer single-building PLUTO lots (`numbldgs=1`, `unitsres>=3`): **{nf_single_mf.height:,}** | Campus (`numbldgs>1`): **{nf_campus.height:,}** (open Class C = {payload['cbl_nonfiler_audit']['nonfiler_campus_total_open_class_c']:,})",
        "",
        "| Era | Non-Filer Mean (N) | IQR Filer Mean (N) | Non-Filer / IQR | MW p | Top-Decile Filer Mean (N) | Non-Filer / Top |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for c in nonfiler_comparisons:
        ni = c["nonfiler_vs_iqr"]
        nt = c["nonfiler_vs_top_decile"]
        if ni.get("insufficient_n") or nt.get("insufficient_n"):
            md.append(f"| `{c['era']}` | insufficient N | — | — | — | — | — |")
        else:
            rr_i = f"{ni['rate_ratio_mean']:.2f}x" if ni["rate_ratio_mean"] else "N/A"
            rr_t = f"{nt['rate_ratio_mean']:.2f}x" if nt["rate_ratio_mean"] else "N/A"
            md.append(
                f"| `{c['era']}` | {ni['group_a']['mean']:.4f} ({ni['group_a']['n']}) | "
                f"{ni['group_b']['mean']:.4f} ({ni['group_b']['n']}) | {rr_i} | {ni['mann_whitney_p']:.4g} | "
                f"{nt['group_b']['mean']:.4f} ({nt['group_b']['n']}) | {rr_t} |"
            )

    cy = payload["complaint_yield_audit"]
    md.extend(
        [
            "",
            "## 2. HPD Complaint Yield (`ygpa-z7cr`) & Unobserved Buildings",
            "",
            f"- Bronx problem rows: **{cy['total_bronx_problem_rows']:,}** | Duplicate-excluded: **{cy['duplicate_excluded_rows']:,}** | Mapped via 1:1 `building_id->BIN`: **{cy['mapped_problem_rows']:,}**",
            f"- Quarantined `building_id->BIN` conflicts: **{cy['building_id_bin_conflicts_quarantined']:,}** | BIN agreement with `ygpa-z7cr.bin`: **{cy['bin_agreement_rate_vs_ygpa_bin']:.2%}**",
            f"- Unobserved audit buildings (`0` open Class C AND `0` complaints): **{cy['audit_buildings_unobserved_n']:,}**",
            "",
            "| Era | Top Yield/Complaint (N) | IQR Yield/Complaint (N) | Yield RR | MW p | Excl-Unobserved Class C/Unit RR | MW p |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for y in yield_comparisons:
        yc = y["class_c_per_complaint"]
        eu = y["open_class_c_per_unit_excl_unobserved"]
        if yc.get("insufficient_n") or eu.get("insufficient_n"):
            md.append(f"| `{y['era']}` | insufficient N | — | — | — | — | — |")
        else:
            rr_y = f"{yc['rate_ratio_mean']:.2f}x" if yc["rate_ratio_mean"] else "N/A"
            rr_e = f"{eu['rate_ratio_mean']:.2f}x" if eu["rate_ratio_mean"] else "N/A"
            md.append(
                f"| `{y['era']}` | {yc['group_a']['mean']:.4f} ({yc['group_a']['n']}) | "
                f"{yc['group_b']['mean']:.4f} ({yc['group_b']['n']}) | {rr_y} | {yc['mann_whitney_p']:.4g} | "
                f"{rr_e} | {eu['mann_whitney_p']:.4g} |"
            )

    (v2_out_dir / "rt1_selection.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[OK] Wrote RT-1 outputs to {v2_out_dir}")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RT-1 Selection Bias & Complaint Yield.")
    add_boro_argument(parser)
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v1-out-dir", type=Path, default=REPO_ROOT / "data" / "out")
    parser.add_argument("--v2-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2-2026-12-11")
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    args = parser.parse_args(argv)
    run_rt1_selection(
        v1_raw_dir=args.v1_raw_dir.resolve(),
        v1_out_dir=args.v1_out_dir.resolve(),
        v2_raw_dir=args.v2_raw_dir.resolve(),
        v2_out_dir=args.v2_out_dir.resolve(),
        boro=args.boro,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
