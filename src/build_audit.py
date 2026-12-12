"""Deterministic DuckDB pipeline, statistical tests, and manifest-signed outputs."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import polars as pl
from scipy.stats import mannwhitneyu

from src.boro import add_boro_argument, get_borough
from src.profile_raw import find_latest_raw_dir, run_profile
from src.receipts import ManifestVerificationError, make_entry, sha256_file, verify_manifest, write_manifest


class AuditInvariantError(RuntimeError):
    """Fail-closed invariant error carrying an exact pre-declared error code."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"{code}: {message}")

REPO_ROOT = Path(__file__).resolve().parent.parent
SQL_PATH = REPO_ROOT / "sql" / "build_audit.sql"
SPEC_PATH = REPO_ROOT / "EXPERIMENT_SPEC.md"
RNG_SEED = 42
N_PERMUTATIONS = 10_000
PIVOT_THRESHOLD = 0.25


def _permutation_pvalue_two_sided(
    x: np.ndarray,
    y: np.ndarray,
    n_perm: int = N_PERMUTATIONS,
    seed: int = RNG_SEED,
) -> float:
    """Two-sided permutation test on difference in means (x - y), fixed RNG seed."""
    rng = np.random.default_rng(seed)
    obs_diff = abs(float(np.mean(x)) - float(np.mean(y)))
    pooled = np.concatenate([x, y])
    n_x = len(x)
    count_ge = 0
    for _ in range(n_perm):
        perm = rng.permutation(pooled)
        diff = abs(float(np.mean(perm[:n_x])) - float(np.mean(perm[n_x:])))
        if diff >= obs_diff - 1e-12:
            count_ge += 1
    return float((1 + count_ge) / (n_perm + 1))


def _group_stats(df: pl.DataFrame, outcome_col: str, count_col: str) -> dict[str, Any]:
    vals = df[outcome_col].to_numpy()
    units = int(df["pluto_unitsres"].sum())
    total_events = int(df[count_col].sum())
    p25, med, p75 = np.percentile(vals, [25, 50, 75])
    return {
        "n_buildings": int(df.height),
        "total_units": units,
        "total_events": total_events,
        "median": float(med),
        "p25": float(p25),
        "p75": float(p75),
        "iqr": float(p75 - p25),
        "mean_per_unit": float(np.mean(vals)),
        "pooled_rate_per_unit": float(total_events / units) if units > 0 else None,
    }


def _compare_top_decile_vs_iqr(
    df: pl.DataFrame,
    exposure_col: str,
    outcome_col: str,
    count_col: str,
    cell_label: str,
) -> dict[str, Any]:
    sub = df.filter(pl.col(exposure_col).is_not_null() & pl.col(outcome_col).is_not_null())
    if sub.height < 10:
        return {
            "cell": cell_label,
            "exposure": exposure_col,
            "outcome": outcome_col,
            "n_total": int(sub.height),
            "insufficient_n": True,
        }

    exp_vals = sub[exposure_col].to_numpy()
    p25, p75, p90 = np.percentile(exp_vals, [25, 75, 90])

    top_decile = sub.filter(pl.col(exposure_col) >= float(p90))
    iqr_peers = sub.filter((pl.col(exposure_col) >= float(p25)) & (pl.col(exposure_col) <= float(p75)))

    if top_decile.height < 2 or iqr_peers.height < 2:
        return {
            "cell": cell_label,
            "exposure": exposure_col,
            "outcome": outcome_col,
            "n_total": int(sub.height),
            "insufficient_n": True,
        }

    top_stats = _group_stats(top_decile, outcome_col, count_col)
    peer_stats = _group_stats(iqr_peers, outcome_col, count_col)

    x = top_decile[outcome_col].to_numpy()
    y = iqr_peers[outcome_col].to_numpy()
    mw = mannwhitneyu(x, y, alternative="two-sided")
    perm_p = _permutation_pvalue_two_sided(x, y, n_perm=N_PERMUTATIONS, seed=RNG_SEED)

    rr_mean = (
        top_stats["mean_per_unit"] / peer_stats["mean_per_unit"]
        if peer_stats["mean_per_unit"] > 0
        else None
    )
    rr_pooled = (
        top_stats["pooled_rate_per_unit"] / peer_stats["pooled_rate_per_unit"]
        if peer_stats["pooled_rate_per_unit"] and peer_stats["pooled_rate_per_unit"] > 0
        else None
    )

    return {
        "cell": cell_label,
        "exposure": exposure_col,
        "outcome": outcome_col,
        "n_total": int(sub.height),
        "insufficient_n": False,
        "exposure_cutoffs": {"p25": float(p25), "p75": float(p75), "p90": float(p90)},
        "top_decile": top_stats,
        "iqr_peers": peer_stats,
        "rate_ratio_mean": rr_mean,
        "rate_ratio_pooled": rr_pooled,
        "mann_whitney_u": float(mw.statistic),
        "mann_whitney_p": float(mw.pvalue),
        "permutation_p": perm_p,
        "n_permutations": N_PERMUTATIONS,
        "rng_seed": RNG_SEED,
    }


def _evaluate_pivot_threshold(exclusion_df: pl.DataFrame, audit_df: pl.DataFrame) -> dict[str, Any]:
    """Evaluate 25% pivot rule on apparent top-decile EUI outliers in raw Bronx MF."""
    raw_pos = exclusion_df.filter(pl.col("site_eui_kbtu_ft").is_not_null() & (pl.col("site_eui_kbtu_ft") > 0))
    if raw_pos.height == 0:
        return {
            "pivot_threshold": PIVOT_THRESHOLD,
            "apparent_top_decile_n": 0,
            "pivot_triggered": False,
        }

    p90_raw = float(np.percentile(raw_pos["site_eui_kbtu_ft"].to_numpy(), 90))
    apparent_top = raw_pos.filter(pl.col("site_eui_kbtu_ft") >= p90_raw)
    n_app = int(apparent_top.height)

    campus_or_multi = apparent_top.filter(
        pl.col("exclusion_reason").is_in(
            ["campus_parent_or_child", "multi_bin_string", "pluto_multi_building_lot"]
        )
    ).height
    implausible_gt_1000 = apparent_top.filter(pl.col("site_eui_kbtu_ft") > 1000.0).height
    meter_audit_gt_500 = apparent_top.filter(
        (pl.col("site_eui_kbtu_ft") > 500.0) & (pl.col("site_eui_kbtu_ft") <= 1000.0)
    ).height
    strict_defect = apparent_top.filter(
        pl.col("exclusion_reason").is_in(
            ["campus_parent_or_child", "multi_bin_string", "pluto_multi_building_lot", "implausible_site_eui_le0_or_gt1000"]
        )
    ).height
    broad_defect = apparent_top.filter(
        pl.col("exclusion_reason").is_in(
            ["campus_parent_or_child", "multi_bin_string", "pluto_multi_building_lot", "implausible_site_eui_le0_or_gt1000"]
        )
        | (pl.col("site_eui_kbtu_ft") > 500.0)
    ).height

    clean_p90 = float(np.percentile(audit_df["site_eui_kbtu_ft"].to_numpy(), 90)) if audit_df.height > 0 else 0.0
    clean_top = audit_df.filter(pl.col("site_eui_kbtu_ft") >= clean_p90) if audit_df.height > 0 else audit_df
    clean_gt_500 = clean_top.filter(pl.col("site_eui_kbtu_ft") > 500.0).height if clean_top.height > 0 else 0

    strict_share = strict_defect / n_app if n_app > 0 else 0.0
    broad_share = broad_defect / n_app if n_app > 0 else 0.0
    return {
        "pivot_threshold": PIVOT_THRESHOLD,
        "raw_positive_eui_rows": int(raw_pos.height),
        "raw_p90_eui_kbtu_ft": p90_raw,
        "apparent_top_decile_n": n_app,
        "campus_or_multi_bldg_in_top_decile": int(campus_or_multi),
        "implausible_gt_1000_in_top_decile": int(implausible_gt_1000),
        "meter_audit_500_to_1000_in_top_decile": int(meter_audit_gt_500),
        "strict_defect_count": int(strict_defect),
        "strict_defect_share": float(strict_share),
        "broad_defect_count": int(broad_defect),
        "broad_defect_share": float(broad_share),
        "clean_included_p90_eui": clean_p90,
        "clean_included_top_decile_n": int(clean_top.height),
        "clean_included_gt_500_n": int(clean_gt_500),
        "pivot_triggered": bool(strict_share > PIVOT_THRESHOLD),
    }


def _render_briefing(summary: dict[str, Any], audit_df: pl.DataFrame, campus_df: pl.DataFrame) -> str:
    yr = summary["report_year"]
    pivot = summary["pivot_audit"]
    lines = [
        f"# Bronx Pilot Briefing Pack — NYC Energy-Waste vs. Housing-Hazard Audit (CY{yr})",
        "",
        f"- **Generated UTC:** `{summary['generated_utc']}`",
        f"- **LL84 Calendar Year:** **CY{yr}** (Socrata `5zyy-y8am`)",
        f"- **HPD Violations Source:** Socrata `wvxf-dwi5` (`boroid = 2`, BIN-level aggregation only)",
        f"- **PLUTO Source:** Socrata `64uk-42ks` (`borough = 'BX'`, `numbldgs = 1` lock)",
        "- **Scope & Causality Guardrail:** This is a deterministic **association audit**, not a causal estimate. "
        "Owner/operator quality is a known confounder not fully controllable in public administrative data.",
        "",
        "## 1. Sample Reconciliation (Fail-Closed)",
        "",
        f"- Raw Bronx LL84 Multifamily rows (CY{yr}): **{summary['raw_bronx_multifamily_rows']:,}**",
        f"- Included single-building BINs (`bronx_bin_audit.parquet`): **{summary['included_bin_count']:,}**",
        f"- Campus / multi-BIN / multi-building-lot rows (`bronx_campus_ledger.parquet`): **{summary['campus_ledger_rows']:,}**",
        "",
        "| Exclusion / Inclusion Reason | Row Count |",
        "|---|---:|",
    ]
    for row in summary["exclusion_counts"]:
        lines.append(f"| `{row['exclusion_reason']}` | {row['row_count']:,} |")

    lines.extend(
        [
            "",
            "## 2. Primary Hypothesis Test: Top-Decile Site EUI (>= P90) vs. IQR Peers (P25–P75)",
            "",
            "Outcome: **Open Class C violations per residential unit** (two-sided Mann-Whitney U and 10,000-draw permutation test, seed=42).",
            "",
            "| Cohort (`borough × era`) | N Top / N IQR | Top Median (IQR) | Peer Median (IQR) | Top Mean / Unit | Peer Mean / Unit | Rate Ratio (Mean) | Mann-Whitney p | Perm p (10k) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for res in summary["eui_open_class_c_results"]:
        if res.get("insufficient_n"):
            lines.append(f"| `{res['cell']}` | insufficient N ({res['n_total']}) | — | — | — | — | — | — | — |")
            continue
        t = res["top_decile"]
        p = res["iqr_peers"]
        rr = f"{res['rate_ratio_mean']:.2f}x" if res["rate_ratio_mean"] is not None else "N/A"
        lines.append(
            f"| `{res['cell']}` | {t['n_buildings']} / {p['n_buildings']} | "
            f"{t['median']:.4f} ({t['iqr']:.4f}) | {p['median']:.4f} ({p['iqr']:.4f}) | "
            f"{t['mean_per_unit']:.4f} | {p['mean_per_unit']:.4f} | {rr} | "
            f"{res['mann_whitney_p']:.4g} | {res['permutation_p']:.4g} |"
        )

    lines.extend(
        [
            "",
            "## 3. 25% Pivot Threshold & Data-Quality Audit",
            "",
            f"- Apparent top-decile threshold in raw Bronx MF (`site_eui > 0`): **{pivot['raw_p90_eui_kbtu_ft']:.2f} kBtu/ft²** (N = {pivot['apparent_top_decile_n']:,})",
            f"- Campus / multi-BIN / multi-building-lot rows in apparent top decile: **{pivot['campus_or_multi_bldg_in_top_decile']:,}**",
            f"- Implausible Site EUI (`> 1000 kBtu/ft²`) in apparent top decile: **{pivot['implausible_gt_1000_in_top_decile']:,}**",
            f"- Strict defect share (campus/multi + `> 1000` EUI): **{pivot['strict_defect_share']:.1%}** (threshold: **{pivot['pivot_threshold']:.0%}**)",
            f"- Pivot condition triggered: **{'YES' if pivot['pivot_triggered'] else 'NO'}**",
            "",
            "## 4. Record-Level Anomaly & Top-Overlap Citations",
            "",
            "### Top Included Single-Building BINs by Open Class C / Unit (Top-Decile EUI)",
            "",
            "| BIN | BBL | Address | Era | Units | Site EUI | Open Class C (Active / No-Access) | Class C / Unit |",
            "|---|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    if audit_df.height > 0:
        p90_clean = float(np.percentile(audit_df["site_eui_kbtu_ft"].to_numpy(), 90))
        top_ex = (
            audit_df.filter(pl.col("site_eui_kbtu_ft") >= p90_clean)
            .sort(["open_class_c_per_unit", "open_class_c"], descending=True)
            .head(10)
        )
        for r in top_ex.iter_rows(named=True):
            addr = r["pluto_address"] or r["address_1"] or ""
            lines.append(
                f"| `{r['bin_7']}` | `{r['bbl_10']}` | {addr} | {r['era']} | {r['pluto_unitsres']} | "
                f"{r['site_eui_kbtu_ft']:.1f} | {r['open_class_c']} ({r['open_active_class_c']} / {r['open_no_access_class_c']}) | "
                f"{r['open_class_c_per_unit']:.3f} |"
            )

    lines.extend(
        [
            "",
            "### Largest Campus / Multi-BIN Rows Quarantined to `bronx_campus_ledger.parquet`",
            "",
            "| LL84 Property ID | Parent ID | Exclusion Reason | Raw BINs | PLUTO `numbldgs` | Site EUI |",
            "|---|---|---|---|---:|---:|",
        ]
    )
    if campus_df.height > 0:
        camp_ex = campus_df.sort("site_eui_kbtu_ft", descending=True, nulls_last=True).head(8)
        for r in camp_ex.iter_rows(named=True):
            raw_bin_disp = (r["raw_bin"] or "")[:40]
            eui_disp = f"{r['site_eui_kbtu_ft']:.1f}" if r["site_eui_kbtu_ft"] is not None else "NULL"
            lines.append(
                f"| `{r['property_id']}` | `{r['parent_property_id']}` | `{r['exclusion_reason']}` | "
                f"`{raw_bin_disp}` | {r['pluto_numbldgs'] if r['pluto_numbldgs'] is not None else 'NULL'} | {eui_disp} |"
            )

    return "\n".join(lines) + "\n"


def run_build_audit(
    raw_dir: Path,
    out_dir: Path,
    target_year: int | None = None,
    *,
    strict_guards: bool = False,
    custom_sql_path: Path | None = None,
    boro: int = 2,
) -> dict[str, Any]:
    """Execute SQL pipeline, enforce fail-closed guards via atomic staging, and sign outputs."""
    boro_spec = get_borough(boro)
    raw_manifest_path = raw_dir / "manifest.json"
    try:
        verify_manifest(raw_manifest_path, base_dir=raw_dir)
    except ManifestVerificationError as exc:
        raise AuditInvariantError("ERR_MANIFEST_CORRUPT", str(exc)) from exc

    profile_json = out_dir / "raw_profile.json"
    if target_year is None:
        if profile_json.is_file():
            prof = json.loads(profile_json.read_text(encoding="utf-8"))
            target_year = int(prof["recommended_report_year"])
        else:
            out_dir.mkdir(parents=True, exist_ok=True)
            prof = run_profile(raw_dir, out_dir, boro=boro)
            target_year = int(prof["recommended_report_year"])

    ll84_path = (raw_dir / boro_spec.ll84_filename).resolve().as_posix()
    hpd_path = (raw_dir / boro_spec.hpd_filename).resolve().as_posix()
    pluto_path = (raw_dir / boro_spec.pluto_filename).resolve().as_posix()
    cbl_file = raw_dir / "dob_cbl_2026.parquet"
    sql_file = custom_sql_path.resolve() if custom_sql_path else SQL_PATH

    out_dir.parent.mkdir(parents=True, exist_ok=True)
    stage_dir = Path(tempfile.mkdtemp(prefix=".stage_audit_", dir=str(out_dir.parent)))
    try:
        con = duckdb.connect(":memory:")
        try:
            con.execute(f"SET VARIABLE target_year = {int(target_year)}")
            con.execute(f"SET VARIABLE target_boro_name = '{boro_spec.name_upper}'")
            con.execute(f"SET VARIABLE target_boro_alt_name = '{boro_spec.name_alt_upper}'")
            con.execute(f"SET VARIABLE target_boro_prefix = '{boro_spec.code_str}'")
            con.execute(f"CREATE OR REPLACE TEMP VIEW raw_ll84 AS SELECT * FROM read_parquet('{ll84_path}')")
            con.execute(f"CREATE OR REPLACE TEMP VIEW raw_hpd AS SELECT * FROM read_parquet('{hpd_path}')")
            con.execute(f"CREATE OR REPLACE TEMP VIEW raw_pluto AS SELECT * FROM read_parquet('{pluto_path}')")
            if cbl_file.is_file():
                con.execute(
                    f"CREATE OR REPLACE TEMP VIEW raw_cbl AS SELECT * FROM read_parquet('{cbl_file.resolve().as_posix()}')"
                )
            else:
                con.execute(
                    """
                    CREATE OR REPLACE TEMP VIEW raw_cbl AS
                    SELECT
                        CAST(NULL AS VARCHAR) AS bin_7,
                        CAST(NULL AS VARCHAR) AS bbl_10,
                        CAST(NULL AS VARCHAR) AS ll97_pathway_col_c,
                        CAST(NULL AS VARCHAR) AS ll97_pathway_col_d,
                        CAST(NULL AS VARCHAR) AS ll84_coverage_col_e,
                        CAST(NULL AS VARCHAR) AS ll84_coverage_col_f
                    WHERE 1=0
                    """
                )

            if strict_guards:
                hpd_dups = con.execute(
                    "SELECT COUNT(*) - COUNT(DISTINCT violationid) FROM raw_hpd WHERE violationid IS NOT NULL"
                ).fetchone()[0]
                if int(hpd_dups) > 0:
                    raise AuditInvariantError("ERR_DUP_VIOLATION_ID", f"Found {hpd_dups} duplicate violationid rows in raw_hpd")

                pluto_dups = con.execute(
                    """
                    SELECT COUNT(*) - COUNT(DISTINCT REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g'))
                    FROM raw_pluto
                    """
                ).fetchone()[0]
                if int(pluto_dups) > 0:
                    raise AuditInvariantError("ERR_CAMPUS_FANOUT", f"Found {pluto_dups} duplicate BBL rows in raw_pluto")

            sql_text = sql_file.read_text(encoding="utf-8")
            con.execute(sql_text)

            # Post-SQL fail-closed invariant gates before emitting any output
            bin_dups = con.execute(
                "SELECT COUNT(*) - COUNT(DISTINCT bin_7) FROM bronx_bin_audit"
            ).fetchone()[0]
            if int(bin_dups) > 0:
                raise AuditInvariantError("ERR_CAMPUS_FANOUT", f"Found {bin_dups} duplicate bin_7 rows in bronx_bin_audit")

            zero_units = con.execute(
                "SELECT COUNT(*) FROM bronx_bin_audit WHERE pluto_unitsres IS NULL OR pluto_unitsres <= 0"
            ).fetchone()[0]
            if int(zero_units) > 0:
                raise AuditInvariantError("ERR_ZERO_UNIT_LEAK", f"Found {zero_units} zero/null unit rows in bronx_bin_audit")

            bad_eui = con.execute(
                "SELECT COUNT(*) FROM bronx_bin_audit WHERE site_eui_kbtu_ft IS NULL OR site_eui_kbtu_ft <= 0"
            ).fetchone()[0]
            if int(bad_eui) > 0:
                raise AuditInvariantError("ERR_NEGATIVE_EUI_LEAK", f"Found {bad_eui} <=0 or null EUI rows in bronx_bin_audit")

            if strict_guards:
                swapped = con.execute(
                    "SELECT COUNT(*) FROM bronx_bin_audit WHERE LEFT(bbl_10, 1) != LEFT(bin_7, 1)"
                ).fetchone()[0]
                if int(swapped) > 0:
                    raise AuditInvariantError("ERR_BBL_BIN_SWAP", f"Found {swapped} BBL/BIN borough mismatches in bronx_bin_audit")

            excl_out = stage_dir / "exclusion_ledger.parquet"
            audit_out = stage_dir / boro_spec.audit_filename
            campus_out = stage_dir / boro_spec.campus_ledger_filename
            excl_csv = stage_dir / "exclusion_ledger_summary.csv"
            hpd_csv = stage_dir / "hpd_status_matrix.csv"

            con.execute(f"COPY exclusion_ledger TO '{excl_out.resolve().as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
            con.execute(f"COPY bronx_bin_audit TO '{audit_out.resolve().as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
            con.execute(f"COPY bronx_campus_ledger TO '{campus_out.resolve().as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
            con.execute(
                f"""
                COPY (
                    SELECT exclusion_reason, COUNT(*) AS row_count
                    FROM exclusion_ledger
                    GROUP BY exclusion_reason
                    ORDER BY row_count DESC, exclusion_reason
                ) TO '{excl_csv.resolve().as_posix()}' (HEADER, DELIMITER ',')
                """
            )
            con.execute(
                f"""
                COPY (
                    SELECT
                        COALESCE(NULLIF(TRIM(violationstatus), ''), '<NULL>') AS violationstatus,
                        COALESCE(NULLIF(TRIM(currentstatus), ''), '<NULL>') AS currentstatus,
                        COUNT(*) AS row_count,
                        SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'A' THEN 1 ELSE 0 END) AS class_a,
                        SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'B' THEN 1 ELSE 0 END) AS class_b,
                        SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C' THEN 1 ELSE 0 END) AS class_c,
                        (UPPER(COALESCE(currentstatus, '')) LIKE '%NO ACCESS%') AS is_no_access,
                        (UPPER(COALESCE(currentstatus, '')) LIKE '%CERTIF%') AS is_certification_status
                    FROM raw_hpd
                    GROUP BY 1, 2, 7, 8
                    ORDER BY row_count DESC, 1, 2
                ) TO '{hpd_csv.resolve().as_posix()}' (HEADER, DELIMITER ',')
                """
            )
        finally:
            con.close()

        exclusion_df = pl.read_parquet(excl_out)
        audit_df = pl.read_parquet(audit_out)
        campus_df = pl.read_parquet(campus_out)

        # Commit staged artifacts to out_dir only after all guards succeeded
        out_dir.mkdir(parents=True, exist_ok=True)
        for staged_file in stage_dir.iterdir():
            shutil.move(str(staged_file), str(out_dir / staged_file.name))
    finally:
        if stage_dir.exists():
            shutil.rmtree(stage_dir, ignore_errors=True)

    excl_out = out_dir / "exclusion_ledger.parquet"
    audit_out = out_dir / boro_spec.audit_filename
    campus_out = out_dir / boro_spec.campus_ledger_filename
    excl_csv = out_dir / "exclusion_ledger_summary.csv"
    hpd_csv = out_dir / "hpd_status_matrix.csv"

    excl_counts = (
        exclusion_df.group_by("exclusion_reason")
        .agg(pl.len().alias("row_count"))
        .sort(["row_count", "exclusion_reason"], descending=[True, False])
        .to_dicts()
    )

    eras = ["pre-1940", "1940-1979", "1980+"]
    eui_open_c = [_compare_top_decile_vs_iqr(audit_df, "site_eui_kbtu_ft", "open_class_c_per_unit", "open_class_c", "all_eras")]
    eui_active_c = [_compare_top_decile_vs_iqr(audit_df, "site_eui_kbtu_ft", "open_active_class_c_per_unit", "open_active_class_c", "all_eras")]
    eui_no_access_c = [_compare_top_decile_vs_iqr(audit_df, "site_eui_kbtu_ft", "open_no_access_class_c_per_unit", "open_no_access_class_c", "all_eras")]
    ll97_open_c = [_compare_top_decile_vs_iqr(audit_df, "ll97_overshoot_intensity_tco2e_sqft", "open_class_c_per_unit", "open_class_c", "all_eras")]

    for era in eras:
        sub = audit_df.filter(pl.col("era") == era)
        eui_open_c.append(_compare_top_decile_vs_iqr(sub, "site_eui_kbtu_ft", "open_class_c_per_unit", "open_class_c", era))
        eui_active_c.append(_compare_top_decile_vs_iqr(sub, "site_eui_kbtu_ft", "open_active_class_c_per_unit", "open_active_class_c", era))
        eui_no_access_c.append(_compare_top_decile_vs_iqr(sub, "site_eui_kbtu_ft", "open_no_access_class_c_per_unit", "open_no_access_class_c", era))
        ll97_open_c.append(_compare_top_decile_vs_iqr(sub, "ll97_overshoot_intensity_tco2e_sqft", "open_class_c_per_unit", "open_class_c", era))

    pivot_audit = _evaluate_pivot_threshold(exclusion_df, audit_df)

    # LL97 vs reported GHG agreement summary
    ghg_cmp = audit_df.filter(
        pl.col("ll97_ghg_recomputed_tco2e").is_not_null()
        & pl.col("reported_ghg_tco2e").is_not_null()
        & (pl.col("reported_ghg_tco2e") > 0)
    )
    ll97_agreement = {
        "n_comparable": int(ghg_cmp.height),
        "median_abs_delta_tco2e": float(ghg_cmp["ll97_vs_reported_ghg_delta"].abs().median()) if ghg_cmp.height > 0 else None,
        "median_ratio_recomputed_to_reported": float(
            (ghg_cmp["ll97_ghg_recomputed_tco2e"] / ghg_cmp["reported_ghg_tco2e"]).median()
        )
        if ghg_cmp.height > 0
        else None,
    }

    summary = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "report_year": int(target_year),
        "raw_dir": str(raw_dir.resolve()),
        "raw_manifest_sha256": sha256_file(raw_manifest_path),
        "spec_sha256": sha256_file(SPEC_PATH) if SPEC_PATH.is_file() else None,
        "cbl_joined": bool(cbl_file.is_file()),
        "raw_bronx_multifamily_rows": int(exclusion_df.height),
        "included_bin_count": int(audit_df.height),
        "campus_ledger_rows": int(campus_df.height),
        "exclusion_counts": excl_counts,
        "ll97_agreement": ll97_agreement,
        "pivot_audit": pivot_audit,
        "eui_open_class_c_results": eui_open_c,
        "eui_open_active_class_c_results": eui_active_c,
        "eui_open_no_access_class_c_results": eui_no_access_c,
        "ll97_overshoot_open_class_c_results": ll97_open_c,
    }

    summary_json = out_dir / "audit_summary.json"
    summary_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    briefing_md = out_dir / boro_spec.briefing_filename
    briefing_md.write_text(_render_briefing(summary, audit_df, campus_df), encoding="utf-8")

    # Manifest for all outputs in data/out
    out_artifacts = [
        (excl_out, "sql/build_audit.sql"),
        (audit_out, "sql/build_audit.sql"),
        (campus_out, "sql/build_audit.sql"),
        (excl_csv, "sql/build_audit.sql"),
        (hpd_csv, "sql/build_audit.sql"),
        (summary_json, "src/build_audit.py"),
        (briefing_md, "src/build_audit.py"),
    ]
    for optional_name in ("raw_profile.json", "raw_profile.md"):
        opt_path = out_dir / optional_name
        if opt_path.is_file():
            out_artifacts.append((opt_path, "src/profile_raw.py"))

    entries = [make_entry(path, out_dir, source=src) for path, src in out_artifacts]
    out_manifest = out_dir / "manifest.json"
    write_manifest(
        out_manifest,
        entries,
        run_metadata={
            "report_year": int(target_year),
            "raw_dir": str(raw_dir.resolve()),
            "raw_manifest_sha256": summary["raw_manifest_sha256"],
        },
        spec_path=SPEC_PATH if SPEC_PATH.is_file() else None,
    )
    verify_manifest(out_manifest, base_dir=out_dir)
    print(
        f"[OK] Built audit for CY{target_year}: {audit_df.height:,} included BINs, "
        f"{campus_df.height:,} campus rows; verified {out_manifest}"
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run deterministic DuckDB audit pipeline.")
    add_boro_argument(parser)
    parser.add_argument("--raw-dir", type=Path, default=None, help="Raw snapshot directory")
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "data" / "out", help="Output directory")
    parser.add_argument("--year", type=int, default=None, help="Override LL84 report_year (default: from raw_profile.json)")
    parser.add_argument("--strict-guards", action="store_true", help="Enable strict pre/post poison-pill guards")
    parser.add_argument("--custom-sql", type=Path, default=None, help="Optional custom SQL file (for poison-pill tests)")
    args = parser.parse_args(argv)

    raw_dir = args.raw_dir.resolve() if args.raw_dir else find_latest_raw_dir(REPO_ROOT / "data" / "raw")
    try:
        run_build_audit(
            raw_dir,
            args.out_dir.resolve(),
            target_year=args.year,
            strict_guards=args.strict_guards,
            custom_sql_path=args.custom_sql,
            boro=args.boro,
        )
    except AuditInvariantError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
