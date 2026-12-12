"""Step 0 read-only reconnaissance profiler -> data/out/raw_profile.{json,md}."""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

import duckdb

from src.boro import ALL_SENTINEL_BINS, add_boro_argument, get_borough
from src.receipts import verify_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent


def find_latest_raw_dir(raw_root: Path) -> Path:
    """Return the latest YYYY-MM-DD snapshot directory under data/raw that has manifest.json."""
    if not raw_root.is_dir():
        raise FileNotFoundError(f"Raw root directory does not exist: {raw_root}")
    candidates = sorted(
        [p for p in raw_root.iterdir() if p.is_dir() and (p / "manifest.json").is_file()],
        key=lambda p: p.name,
        reverse=True,
    )
    if not candidates:
        raise FileNotFoundError(f"No verified snapshot directories with manifest.json found under {raw_root}")
    return candidates[0]


def _query_dicts(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict[str, Any]]:
    cur = con.execute(sql)
    cols = [desc[0] for desc in cur.description]
    rows = cur.fetchall()
    return [dict(zip(cols, row)) for row in rows]


def run_profile(raw_dir: Path, out_dir: Path, boro: int = 2) -> dict[str, Any]:
    """Run read-only Step 0 profiling against verified raw Parquets."""
    boro_spec = get_borough(boro)
    manifest = verify_manifest(raw_dir / "manifest.json", base_dir=raw_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    ll84_path = (raw_dir / boro_spec.ll84_filename).resolve().as_posix()
    hpd_path = (raw_dir / boro_spec.hpd_filename).resolve().as_posix()
    pluto_path = (raw_dir / boro_spec.pluto_filename).resolve().as_posix()

    con = duckdb.connect(":memory:")
    try:
        # 1. HPD (violationstatus, currentstatus) enumeration
        hpd_status_pairs = _query_dicts(
            con,
            f"""
            WITH base AS (
                SELECT
                    COALESCE(NULLIF(TRIM(violationstatus), ''), '<NULL>') AS violationstatus,
                    COALESCE(NULLIF(TRIM(currentstatus), ''), '<NULL>') AS currentstatus,
                    UPPER(TRIM(COALESCE(class, ''))) AS vclass
                FROM read_parquet('{hpd_path}')
            ),
            tot AS (SELECT COUNT(*) AS n_all FROM base)
            SELECT
                b.violationstatus,
                b.currentstatus,
                COUNT(*) AS row_count,
                ROUND(100.0 * COUNT(*) / t.n_all, 4) AS pct_of_total,
                SUM(CASE WHEN b.vclass = 'A' THEN 1 ELSE 0 END) AS class_a_count,
                SUM(CASE WHEN b.vclass = 'B' THEN 1 ELSE 0 END) AS class_b_count,
                SUM(CASE WHEN b.vclass = 'C' THEN 1 ELSE 0 END) AS class_c_count,
                (UPPER(b.currentstatus) LIKE '%NO ACCESS%') AS is_no_access,
                (UPPER(b.currentstatus) LIKE '%CERTIF%') AS is_certification_status
            FROM base b
            CROSS JOIN tot t
            GROUP BY b.violationstatus, b.currentstatus, t.n_all
            ORDER BY row_count DESC, b.violationstatus, b.currentstatus
            """,
        )

        hpd_bin_quality = _query_dicts(
            con,
            f"""
            WITH norm AS (
                SELECT
                    REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', '') AS bin_clean,
                    UPPER(TRIM(COALESCE(class, ''))) AS vclass,
                    LOWER(TRIM(COALESCE(violationstatus, ''))) AS vstatus
                FROM read_parquet('{hpd_path}')
            )
            SELECT
                COUNT(*) AS total_rows,
                SUM(CASE WHEN REGEXP_MATCHES(bin_clean, '^[1-5][0-9]{{6}}$')
                              AND bin_clean NOT IN ('1000000','2000000','3000000','4000000','5000000','2999999','3999999')
                         THEN 1 ELSE 0 END) AS valid_bin_rows,
                SUM(CASE WHEN NOT REGEXP_MATCHES(bin_clean, '^[1-5][0-9]{{6}}$')
                              OR bin_clean IN ('1000000','2000000','3000000','4000000','5000000','2999999','3999999')
                         THEN 1 ELSE 0 END) AS missing_or_invalid_bin_rows,
                SUM(CASE WHEN vstatus = 'open' AND vclass = 'C' THEN 1 ELSE 0 END) AS open_class_c_total,
                SUM(CASE WHEN vstatus = 'open' AND vclass = 'C'
                              AND (NOT REGEXP_MATCHES(bin_clean, '^[1-5][0-9]{{6}}$')
                                   OR bin_clean IN ('1000000','2000000','3000000','4000000','5000000','2999999','3999999'))
                         THEN 1 ELSE 0 END) AS open_class_c_missing_bin
            FROM norm
            """,
        )[0]

        # 2. LL84 CY comparison (all Bronx rows vs Bronx Multifamily)
        ll84_years = _query_dicts(
            con,
            f"""
            WITH base AS (
                SELECT
                    TRY_CAST(report_year AS INTEGER) AS report_year,
                    property_id,
                    LOWER(TRIM(COALESCE(NULLIF(NULLIF(TRIM(primary_property_type), ''), 'Not Available'), primary_property_type_self))) AS prop_type,
                    TRY_CAST(NULLIF(NULLIF(TRIM(site_eui_kbtu_ft), ''), 'Not Available') AS DOUBLE) AS site_eui,
                    TRY_CAST(NULLIF(NULLIF(TRIM(total_location_based_ghg), ''), 'Not Available') AS DOUBLE) AS ghg,
                    NULLIF(NULLIF(TRIM(nyc_building_identification), ''), 'Not Available') AS raw_bin,
                    NULLIF(NULLIF(TRIM(nyc_borough_block_and_lot), ''), 'Not Available') AS raw_bbl
                FROM read_parquet('{ll84_path}')
            )
            SELECT
                report_year,
                COUNT(*) AS all_bronx_rows,
                SUM(CASE WHEN prop_type = 'multifamily housing' THEN 1 ELSE 0 END) AS mf_rows,
                COUNT(DISTINCT CASE WHEN prop_type = 'multifamily housing' THEN property_id END) AS mf_distinct_property_ids,
                SUM(CASE WHEN prop_type = 'multifamily housing' AND site_eui IS NOT NULL THEN 1 ELSE 0 END) AS mf_non_null_eui,
                ROUND(100.0 * SUM(CASE WHEN prop_type = 'multifamily housing' AND site_eui IS NOT NULL THEN 1 ELSE 0 END)
                      / NULLIF(SUM(CASE WHEN prop_type = 'multifamily housing' THEN 1 ELSE 0 END), 0), 2) AS mf_non_null_eui_pct,
                SUM(CASE WHEN prop_type = 'multifamily housing' AND site_eui > 0 AND site_eui <= 1000 THEN 1 ELSE 0 END) AS mf_valid_eui,
                ROUND(100.0 * SUM(CASE WHEN prop_type = 'multifamily housing' AND site_eui > 0 AND site_eui <= 1000 THEN 1 ELSE 0 END)
                      / NULLIF(SUM(CASE WHEN prop_type = 'multifamily housing' THEN 1 ELSE 0 END), 0), 2) AS mf_valid_eui_pct,
                SUM(CASE WHEN prop_type = 'multifamily housing' AND (site_eui <= 0 OR site_eui > 1000) THEN 1 ELSE 0 END) AS mf_implausible_eui,
                SUM(CASE WHEN prop_type = 'multifamily housing' AND site_eui > 500 THEN 1 ELSE 0 END) AS mf_eui_gt_500,
                SUM(CASE WHEN prop_type = 'multifamily housing' AND ghg IS NOT NULL THEN 1 ELSE 0 END) AS mf_non_null_ghg,
                SUM(CASE WHEN prop_type = 'multifamily housing' AND raw_bin IS NOT NULL THEN 1 ELSE 0 END) AS mf_non_null_bin,
                SUM(CASE WHEN prop_type = 'multifamily housing' AND raw_bbl IS NOT NULL THEN 1 ELSE 0 END) AS mf_non_null_bbl
            FROM base
            GROUP BY report_year
            ORDER BY report_year
            """,
        )

        # Deterministic CY2024 vs CY2025 selection
        by_year = {row["report_year"]: row for row in ll84_years if row["report_year"] is not None}
        y24 = by_year.get(2024)
        y25 = by_year.get(2025)
        if y25 and y24 and y24["mf_rows"] > 0:
            ratio_25_24 = y25["mf_rows"] / y24["mf_rows"]
            if ratio_25_24 >= 0.90 and float(y25["mf_valid_eui_pct"] or 0.0) >= 85.0:
                recommended_year = 2025
                selection_reason = (
                    f"CY2025 has {y25['mf_rows']} Bronx multifamily rows ({ratio_25_24:.1%} of CY2024's "
                    f"{y24['mf_rows']}) and {y25['mf_valid_eui_pct']}% valid Site EUI (0 < EUI <= 1000)."
                )
            else:
                recommended_year = 2024
                selection_reason = (
                    f"CY2024 selected because CY2025 completeness/volume fell below threshold "
                    f"(ratio={ratio_25_24:.1%}, valid_eui={y25['mf_valid_eui_pct']}%)."
                )
        elif y24:
            recommended_year = 2024
            selection_reason = "CY2024 is the latest available complete year."
        else:
            recommended_year = max(by_year.keys())
            selection_reason = f"Selected latest available year {recommended_year}."

        # 3. Campus, multi-BIN, multi-BBL, and PLUTO.numbldgs audit for CY2024 & CY2025
        campus_pluto_audit = _query_dicts(
            con,
            f"""
            WITH pluto AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') AS bbl_10,
                    TRY_CAST(numbldgs AS INTEGER) AS numbldgs,
                    TRY_CAST(unitsres AS INTEGER) AS unitsres
                FROM read_parquet('{pluto_path}')
                QUALIFY ROW_NUMBER() OVER (PARTITION BY REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') ORDER BY bbl) = 1
            ),
            all_ll84 AS (
                SELECT
                    TRY_CAST(report_year AS INTEGER) AS report_year,
                    TRIM(property_id) AS property_id,
                    TRIM(COALESCE(parent_property_id, '')) AS parent_property_id,
                    LOWER(TRIM(COALESCE(NULLIF(NULLIF(TRIM(primary_property_type), ''), 'Not Available'), primary_property_type_self))) AS prop_type,
                    TRIM(COALESCE(nyc_building_identification, '')) AS raw_bin,
                    TRIM(COALESCE(nyc_borough_block_and_lot, '')) AS raw_bbl,
                    TRY_CAST(NULLIF(NULLIF(TRIM(number_of_buildings), ''), 'Not Available') AS DOUBLE) AS ll84_numbldgs
                FROM read_parquet('{ll84_path}')
                WHERE TRY_CAST(report_year AS INTEGER) IN (2024, 2025)
            ),
            parent_ids AS (
                SELECT DISTINCT report_year, parent_property_id AS pid
                FROM all_ll84
                WHERE parent_property_id != ''
                  AND NOT LOWER(parent_property_id) LIKE 'not applicable%'
            ),
            mf AS (
                SELECT
                    a.*,
                    (a.parent_property_id != '' AND NOT LOWER(a.parent_property_id) LIKE 'not applicable%') AS has_parent,
                    (p_self.pid IS NOT NULL) AS is_campus_parent,
                    (REGEXP_MATCHES(a.raw_bin, '[;,/]')
                     OR LEN(STRING_SPLIT(REGEXP_REPLACE(TRIM(a.raw_bin), '\\s+', ' ', 'g'), ' ')) > 1) AS has_multi_bin_delim,
                    (a.raw_bin LIKE '%;%') AS has_semicolon_bin,
                    (a.raw_bin LIKE '%,%') AS has_comma_bin,
                    (REGEXP_MATCHES(a.raw_bbl, '[;,/]')
                     OR LEN(STRING_SPLIT(REGEXP_REPLACE(TRIM(a.raw_bbl), '\\s+', ' ', 'g'), ' ')) > 1) AS has_multi_bbl_delim,
                    REGEXP_REPLACE(REGEXP_REPLACE(a.raw_bin, '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_digits,
                    REGEXP_REPLACE(REGEXP_REPLACE(a.raw_bbl, '\\.0+$', ''), '[^0-9]', '', 'g') AS bbl_digits
                FROM all_ll84 a
                LEFT JOIN parent_ids p_self
                  ON a.report_year = p_self.report_year AND a.property_id = p_self.pid
                WHERE a.prop_type = 'multifamily housing'
            ),
            joined AS (
                SELECT
                    m.*,
                    (REGEXP_MATCHES(m.bin_digits, '^[1-5][0-9]{{6}}$')
                     AND NOT m.has_multi_bin_delim
                     AND m.bin_digits NOT IN ('1000000','2000000','3000000','4000000','5000000','2999999','3999999')) AS is_valid_single_bin,
                    pl.bbl_10 AS pluto_bbl,
                    pl.numbldgs AS pluto_numbldgs,
                    pl.unitsres AS pluto_unitsres
                FROM mf m
                LEFT JOIN pluto pl
                  ON (NOT m.has_multi_bbl_delim) AND m.bbl_digits = pl.bbl_10
            )
            SELECT
                report_year,
                COUNT(*) AS mf_rows,
                SUM(CASE WHEN has_parent OR is_campus_parent OR ll84_numbldgs > 1 THEN 1 ELSE 0 END) AS campus_parent_or_child_rows,
                SUM(CASE WHEN has_multi_bin_delim THEN 1 ELSE 0 END) AS multi_bin_delim_rows,
                SUM(CASE WHEN has_semicolon_bin THEN 1 ELSE 0 END) AS semicolon_bin_rows,
                SUM(CASE WHEN has_comma_bin THEN 1 ELSE 0 END) AS comma_bin_rows,
                SUM(CASE WHEN has_multi_bbl_delim THEN 1 ELSE 0 END) AS multi_bbl_delim_rows,
                SUM(CASE WHEN NOT is_valid_single_bin AND NOT has_multi_bin_delim THEN 1 ELSE 0 END) AS missing_or_placeholder_bin_rows,
                SUM(CASE WHEN pluto_bbl IS NULL THEN 1 ELSE 0 END) AS unmatched_pluto_rows,
                SUM(CASE WHEN pluto_numbldgs = 1 THEN 1 ELSE 0 END) AS pluto_numbldgs_eq_1,
                SUM(CASE WHEN pluto_numbldgs > 1 THEN 1 ELSE 0 END) AS pluto_numbldgs_gt_1,
                SUM(CASE WHEN pluto_bbl IS NOT NULL AND (pluto_numbldgs IS NULL OR pluto_numbldgs <= 0) THEN 1 ELSE 0 END) AS pluto_numbldgs_le_0_or_null,
                SUM(CASE WHEN NOT (has_parent OR is_campus_parent OR ll84_numbldgs > 1)
                              AND is_valid_single_bin
                              AND pluto_numbldgs = 1
                              AND pluto_unitsres > 0 THEN 1 ELSE 0 END) AS clean_single_bldg_candidate_rows,
                COUNT(DISTINCT CASE WHEN NOT (has_parent OR is_campus_parent OR ll84_numbldgs > 1)
                                         AND is_valid_single_bin
                                         AND pluto_numbldgs = 1
                                         AND pluto_unitsres > 0 THEN bin_digits END) AS clean_single_bldg_distinct_bins
            FROM joined
            GROUP BY report_year
            ORDER BY report_year
            """,
        )
    finally:
        con.close()

    profile = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "raw_dir": str(raw_dir.resolve()),
        "raw_spec_sha256": manifest.get("spec_sha256"),
        "recommended_report_year": recommended_year,
        "year_selection_reason": selection_reason,
        "hpd_bin_quality": hpd_bin_quality,
        "hpd_status_pairs": hpd_status_pairs,
        "ll84_years": ll84_years,
        "campus_pluto_audit": campus_pluto_audit,
    }

    json_path = out_dir / "raw_profile.json"
    json_path.write_text(json.dumps(profile, indent=2, default=str) + "\n", encoding="utf-8")

    # Render concise Markdown report
    lines: list[str] = [
        "# Step 0 Raw Data Profile — Bronx Pilot",
        "",
        f"- **Raw snapshot:** `{raw_dir.name}`",
        f"- **Generated UTC:** `{profile['generated_utc']}`",
        f"- **Recommended LL84 Calendar Year:** **{recommended_year}** — {selection_reason}",
        "",
        "## 1. HPD Violations (`wvxf-dwi5`) Status Enumeration (Bronx `boroid = 2`)",
        "",
        f"- Total rows: **{hpd_bin_quality['total_rows']:,}**",
        f"- Valid 7-digit BIN rows: **{hpd_bin_quality['valid_bin_rows']:,}** | Missing/placeholder BIN rows: **{hpd_bin_quality['missing_or_invalid_bin_rows']:,}**",
        f"- Open Class C total: **{hpd_bin_quality['open_class_c_total']:,}** (missing/invalid BIN: **{hpd_bin_quality['open_class_c_missing_bin']:,}**)",
        "",
        "| `violationstatus` | `currentstatus` | Rows | Share % | Class A | Class B | Class C | No Access | Cert Status |",
        "|---|---|---:|---:|---:|---:|---:|---|---|",
    ]
    for row in hpd_status_pairs:
        lines.append(
            f"| `{row['violationstatus']}` | `{row['currentstatus']}` | {row['row_count']:,} | {row['pct_of_total']}% | "
            f"{row['class_a_count']:,} | {row['class_b_count']:,} | {row['class_c_count']:,} | "
            f"{'YES' if row['is_no_access'] else 'no'} | {'YES' if row['is_certification_status'] else 'no'} |"
        )

    lines.extend(
        [
            "",
            "## 2. LL84 (`5zyy-y8am`) Bronx Calendar Year Comparison",
            "",
            "| Year | All Bronx Rows | Multifamily Rows | Distinct MF Property IDs | Non-Null EUI (%) | Valid EUI 0<EUI<=1000 (%) | Implausible EUI (<=0 or >1000) | EUI > 500 | Non-Null GHG |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in ll84_years:
        lines.append(
            f"| {row['report_year']} | {row['all_bronx_rows']:,} | {row['mf_rows']:,} | {row['mf_distinct_property_ids']:,} | "
            f"{row['mf_non_null_eui']:,} ({row['mf_non_null_eui_pct']}%) | {row['mf_valid_eui']:,} ({row['mf_valid_eui_pct']}%) | "
            f"{row['mf_implausible_eui']:,} | {row['mf_eui_gt_500']:,} | {row['mf_non_null_ghg']:,} |"
        )

    lines.extend(
        [
            "",
            "## 3. Campus, Multi-BIN, Multi-BBL & PLUTO (`64uk-42ks`) Overlap (CY2024 vs CY2025 MF)",
            "",
            "| Year | MF Rows | Campus Parent/Child | Multi-BIN (`;`/`,`/space) | Multi-BBL | Missing/Placeholder BIN | Unmatched PLUTO | `numbldgs = 1` | `numbldgs > 1` | Clean Candidate Rows (Distinct BINs) |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in campus_pluto_audit:
        lines.append(
            f"| {row['report_year']} | {row['mf_rows']:,} | {row['campus_parent_or_child_rows']:,} | "
            f"{row['multi_bin_delim_rows']:,} ({row['semicolon_bin_rows']:,} `;`, {row['comma_bin_rows']:,} `,`) | "
            f"{row['multi_bbl_delim_rows']:,} | {row['missing_or_placeholder_bin_rows']:,} | {row['unmatched_pluto_rows']:,} | "
            f"{row['pluto_numbldgs_eq_1']:,} | {row['pluto_numbldgs_gt_1']:,} | "
            f"{row['clean_single_bldg_candidate_rows']:,} ({row['clean_single_bldg_distinct_bins']:,}) |"
        )

    md_path = out_dir / "raw_profile.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[OK] Wrote {json_path} and {md_path} (recommended_year={recommended_year})")
    return profile


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Step 0 read-only raw data profiler.")
    add_boro_argument(parser)
    parser.add_argument("--raw-dir", type=Path, default=None, help="Raw snapshot directory (defaults to latest under data/raw)")
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "data" / "out", help="Output directory")
    args = parser.parse_args(argv)

    raw_dir = args.raw_dir.resolve() if args.raw_dir else find_latest_raw_dir(REPO_ROOT / "data" / "raw")
    run_profile(raw_dir, args.out_dir.resolve(), boro=args.boro)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
