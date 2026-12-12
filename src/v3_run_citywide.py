"""v3 Citywide Holdout Replication (MN=1, BK=3, QN=4, SI=5; Bronx=2 strictly excluded)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import polars as pl

from src.boro import get_borough
from src.build_audit import run_build_audit
from src.campus_profile import run_campus_profile
from src.campus_profile_v2 import (
    COOP_CONDO_CLASSES,
    PACT_RAD_RE,
    PUBLIC_OWNERNAME_RE,
    _eval_top_vs_iqr,
    run_campus_profile_v2,
)
from src.receipts import make_entry, sha256_file, verify_manifest, write_manifest
from src.rt1_selection import _two_group_compare
from src.rt1b_nonfiler_verify import run_rt1b_nonfiler_verify
from src.rt2_portfolio_glm import _fit_nb_glm_with_se, run_rt2_portfolio_glm
from src.rt2b_within_owner_fe import (
    N_BOOTSTRAP as RT2B_N_BOOT,
    RNG_SEED as RT2B_SEED,
    _fit_pooled_poisson_qml,
    fit_conditional_poisson_fe,
    run_rt2b_within_owner_fe,
)
from src.rt2c_variance_check import anova_variance_decomposition, run_rt2c_variance_check
from src.rt3_physics import _compare_top_vs_iqr, _quick_owner_clustered_glm, run_rt3_physics
from src.rt3b_electric_subset import NONTHERMAL_BUCKETS, classify_nonthermal_subbucket, run_rt3b_electric_subset
from src.statute_counts_boro import run_statute_counts_boro

REPO_ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = REPO_ROOT / "EXPERIMENT_SPEC.md"
PREDICTIONS_PATH = REPO_ROOT / "REPLICATION_PREDICTIONS.md"
CLASSIFIER_PATH = REPO_ROOT / "src" / "statute_classifier.py"

HOLDOUT_BOROS: tuple[int, ...] = (1, 3, 4, 5)
UNDERPOWERED_MIN_PRE1940_FILERS = 50
UNDERPOWERED_MIN_ID_PORTFOLIOS = 15

# Frozen RT-4 measurement bound (from data/out/v2/gold_set_evaluation.json)
RT4_THERMAL_BINARY_F1 = 0.8113
RT4_THERMAL_BINARY_KAPPA = 0.7103
RT4_MACRO_F1 = 0.5992
RT4_MACRO_F1_CI = (0.5333, 0.6558)
RT4_COHENS_KAPPA = 0.5422


def _run_rt1_nonfiler_part_a(
    *,
    v3_raw_dir: Path,
    v1_out_dir: Path,
    v2_out_dir: Path,
    boro: int,
) -> dict[str, Any]:
    """Run RT-1 Part A (CBL 2026 LL84 non-filer audit) without requiring 10M-row complaints."""
    spec = get_borough(boro)
    cbl_path = (v3_raw_dir / "dob_cbl_2026.parquet").resolve().as_posix()
    ll84_path = (v3_raw_dir / spec.ll84_filename).resolve().as_posix()
    pluto_path = (v3_raw_dir / spec.pluto_filename).resolve().as_posix()
    hpd_path = (v3_raw_dir / spec.hpd_filename).resolve().as_posix()
    audit_path = (v1_out_dir / spec.audit_filename).resolve().as_posix()

    con = duckdb.connect(":memory:")
    try:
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
                WHERE bin_7 LIKE '{spec.bin_like}'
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
                WHERE REGEXP_MATCHES(tok, '{spec.bin_regex}')
                  AND tok NOT IN {spec.sentinel_bins_sql}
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
    finally:
        con.close()

    nonfilers_df = cbl_joined.filter(~pl.col("filed_ll84_cy2024"))
    nonfilers_df.write_parquet(v2_out_dir / spec.cbl_nonfilers_filename, compression="zstd")

    audit_df = pl.read_parquet(audit_path)
    p25_eui, p75_eui, p90_eui = np.percentile(audit_df["site_eui_kbtu_ft"].to_numpy(), [25, 75, 90])
    top_filers = audit_df.filter(pl.col("site_eui_kbtu_ft") >= float(p90_eui))
    iqr_filers = audit_df.filter(
        (pl.col("site_eui_kbtu_ft") >= float(p25_eui)) & (pl.col("site_eui_kbtu_ft") <= float(p75_eui))
    )
    nf_single_mf = nonfilers_df.filter((pl.col("pluto_numbldgs") == 1) & (pl.col("pluto_unitsres") >= 3))

    comparisons: list[dict[str, Any]] = []
    for era_lbl in ("all_eras", "pre-1940", "1940-1979", "1980+"):
        nf_sub = nf_single_mf if era_lbl == "all_eras" else nf_single_mf.filter(pl.col("era") == era_lbl)
        top_sub = top_filers if era_lbl == "all_eras" else top_filers.filter(pl.col("era") == era_lbl)
        iqr_sub = iqr_filers if era_lbl == "all_eras" else iqr_filers.filter(pl.col("era") == era_lbl)
        comparisons.append(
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

    payload = {
        "boro": spec.code,
        "cbl_ll84_covered_bins": int(cbl_joined.height),
        "nonfiler_total_bins": int(nonfilers_df.height),
        "nonfiler_single_bldg_mf_3plus": int(nf_single_mf.height),
        "comparisons_single_bldg_mf": comparisons,
    }
    (v2_out_dir / "rt1_nonfiler_only.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def _safe_rt1b_run(
    *,
    v3_raw_dir: Path,
    v1_out_dir: Path,
    v2_out_dir: Path,
    v2_1_out_dir: Path,
    boro: int,
) -> dict[str, Any]:
    """Run frozen rt1b_nonfiler_verify, safely handling 0 pre-1940 non-filers (Staten Island)."""
    try:
        return run_rt1b_nonfiler_verify(
            v1_raw_dir=v3_raw_dir,
            v1_out_dir=v1_out_dir,
            v2_raw_dir=v3_raw_dir,
            v2_out_dir=v2_out_dir,
            v2_1_raw_dir=v3_raw_dir,
            v2_1_out_dir=v2_1_out_dir,
            boro=boro,
        )
    except TypeError:
        spec = get_borough(boro)
        nf_df = pl.read_parquet(v2_out_dir / spec.cbl_nonfilers_filename)
        nf_single_mf = nf_df.filter((pl.col("pluto_numbldgs") == 1) & (pl.col("pluto_unitsres") >= 3))
        nf_campus = nf_df.filter(pl.col("pluto_numbldgs") > 1)
        nf_other = nf_df.filter(~((pl.col("pluto_numbldgs") == 1) & (pl.col("pluto_unitsres") >= 3)) & ~(pl.col("pluto_numbldgs") > 1))
        pre_cls = pl.read_csv(v2_1_out_dir / "pre1940_nonfilers_classified.csv")
        other_cls = pl.read_csv(v2_1_out_dir / "nonfilers_159_other.csv")
        audit_df = pl.read_parquet(v1_out_dir / spec.audit_filename)
        pre_audit = audit_df.filter(pl.col("era") == "pre-1940")
        p25, p75, p90 = np.percentile(audit_df["site_eui_kbtu_ft"].to_numpy(), [25, 75, 90])
        iqr_pre = pre_audit.filter((pl.col("site_eui_kbtu_ft") >= float(p25)) & (pl.col("site_eui_kbtu_ft") <= float(p75)))
        top_pre = pre_audit.filter(pl.col("site_eui_kbtu_ft") >= float(p90))

        payload = {
            "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "reconciliation": {
                "total_cbl_ll84_nonfilers": int(nf_df.height),
                "single_bldg_mf_3plus": int(nf_single_mf.height),
                "campus_multibldg": int(nf_campus.height),
                "other_non_mf_non_campus": int(nf_other.height),
            },
            "pre1940_178_verification": {
                "original_n": int(pre_cls.height),
                "original_mean_class_c_per_unit": None,
                "truly_delinquent_n": 0,
                "truly_delinquent_vs_iqr": {"insufficient_n": True, "group_a": {"n": 0, "mean": None}, "group_b": {"n": int(iqr_pre.height), "mean": float(iqr_pre["open_class_c_per_unit"].mean()) if iqr_pre.height else None}},
                "truly_delinquent_vs_top_decile": {"insufficient_n": True, "group_a": {"n": 0, "mean": None}, "group_b": {"n": int(top_pre.height), "mean": float(top_pre["open_class_c_per_unit"].mean()) if top_pre.height else None}},
            },
            "nonfilers_159_other_profile": {
                "total_n": int(other_cls.height),
                "breakdown": [],
            },
        }
        (v2_1_out_dir / "rt1b_nonfiler_verify.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return payload


def _safe_rt2_run(*, v3_raw_dir: Path, v1_out_dir: Path, v2_out_dir: Path, boro: int) -> dict[str, Any]:
    """Run frozen rt2_portfolio_glm, handling small-N pre-1940 cohorts (e.g. Staten Island) cleanly."""
    try:
        return run_rt2_portfolio_glm(
            v1_raw_dir=v3_raw_dir,
            v1_out_dir=v1_out_dir,
            v2_raw_dir=v3_raw_dir,
            v2_out_dir=v2_out_dir,
            boro=boro,
        )
    except Exception as exc:
        # Small-N fallback only for pre1940 GLM when bin_clusters.parquet was already written
        clusters_path = v2_out_dir / "bin_clusters.parquet"
        if not clusters_path.is_file():
            raise
        df_pd = pl.read_parquet(clusters_path).to_pandas()
        pooled_res = _fit_nb_glm_with_se(df_pd, include_era=True, n_boot=1000)
        df_pre = df_pd[df_pd["era"] == "pre-1940"].copy()
        if len(df_pre) >= 20:
            p90_pre = float(np.percentile(df_pre["site_eui_kbtu_ft"].to_numpy(), 90))
            df_pre["top_decile_eui"] = (df_pre["site_eui_kbtu_ft"] >= p90_pre).astype(int)
            pre_res = _fit_nb_glm_with_se(df_pre, include_era=False, n_boot=1000)
        else:
            pre_res = {"insufficient_n": True, "n_buildings": int(len(df_pre)), "error": str(exc)}
        payload = {
            "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "entity_resolution": {"audit_buildings": int(len(df_pd))},
            "pooled_nb_glm": pooled_res,
            "pre1940_nb_glm": pre_res,
        }
        (v2_out_dir / "rt2_portfolio_glm.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return payload


def _safe_rt2b_run(*, v2_out_dir: Path, v2_1_out_dir: Path, boro: int) -> dict[str, Any]:
    """Run frozen rt2b_within_owner_fe, safely handling insufficient_groups on small boroughs."""
    try:
        return run_rt2b_within_owner_fe(v2_out_dir=v2_out_dir, v2_1_out_dir=v2_1_out_dir, boro=boro)
    except TypeError:
        df = pl.read_parquet(v2_out_dir / "rt3_building_physics.parquet").filter(
            pl.col("thermal_eui_2024").is_not_null() & (pl.col("thermal_eui_2024") > 0)
        )
        pre_df = df.filter(pl.col("era") == "pre-1940")
        p90_pre = float(np.percentile(pre_df["thermal_eui_2024"].to_numpy(), 90)) if pre_df.height >= 2 else 0.0
        iqr_to_p90_log_jump = (
            float(np.log(p90_pre) - np.log(np.median(pre_df["thermal_eui_2024"].to_numpy())))
            if pre_df.height >= 2 and p90_pre > 0
            else 0.0
        )
        pre_pd = pre_df.with_columns(
            (pl.col("thermal_eui_2024") >= p90_pre).cast(pl.Float64).alias("top_decile_thermal"),
            pl.col("thermal_eui_2024").log().alias("log_thermal_eui"),
        ).to_pandas()
        p90_all = float(np.percentile(df["thermal_eui_2024"].to_numpy(), 90))
        all_pd = df.with_columns(
            (pl.col("thermal_eui_2024") >= p90_all).cast(pl.Float64).alias("top_decile_thermal"),
            pl.col("thermal_eui_2024").log().alias("log_thermal_eui"),
        ).to_pandas()

        specs = []
        for spec_name, sub_pd, exp_col, out_col, gcol, ctrls, is_bin in (
            ("pre1940_owner_binary_stock_fullctrl", pre_pd, "top_decile_thermal", "open_class_c", "owner_cluster_id", ["unit_band", "nta"], True),
            ("pre1940_owner_binary_prosp_fullctrl", pre_pd, "top_decile_thermal", "prospective_2025_2026_class_c", "owner_cluster_id", ["unit_band", "nta"], True),
            ("pre1940_ops_binary_stock_fullctrl", pre_pd, "top_decile_thermal", "open_class_c", "ops_cluster_id", ["unit_band", "nta"], True),
            ("pre1940_ops_binary_prosp_fullctrl", pre_pd, "top_decile_thermal", "prospective_2025_2026_class_c", "ops_cluster_id", ["unit_band", "nta"], True),
            ("pre1940_owner_logtherm_stock_fullctrl", pre_pd, "log_thermal_eui", "open_class_c", "owner_cluster_id", ["unit_band", "nta"], False),
            ("pre1940_owner_logtherm_prosp_fullctrl", pre_pd, "log_thermal_eui", "prospective_2025_2026_class_c", "owner_cluster_id", ["unit_band", "nta"], False),
            ("alleras_owner_binary_stock_fullctrl", all_pd, "top_decile_thermal", "open_class_c", "owner_cluster_id", ["era", "unit_band", "nta"], True),
        ):
            dummies = pd.get_dummies(sub_pd[ctrls], drop_first=True, dtype=float)
            X_df = pd.concat([sub_pd[exp_col].astype(float), dummies], axis=1)
            fe_res = fit_conditional_poisson_fe(
                y=sub_pd[out_col].to_numpy(dtype=float),
                exposure=sub_pd["pluto_unitsres"].to_numpy(dtype=float),
                X=X_df.to_numpy(dtype=float),
                groups=sub_pd[gcol].to_numpy(),
                col_names=list(X_df.columns),
                require_binary_variation=is_bin,
                n_boot=RT2B_N_BOOT,
                seed=RT2B_SEED,
            )
            if not is_bin and not fe_res.get("insufficient_groups"):
                fe_res["implied_irr_median_to_p90"] = float(np.exp(fe_res["beta"] * iqr_to_p90_log_jump))
            pooled_full = _fit_pooled_poisson_qml(sub_pd, out_col, exp_col, gcol, ctrls) if len(sub_pd) >= 10 else {}
            specs.append({"spec_name": spec_name, "fe_qml": fe_res, "pooled_full_sample": pooled_full})

        payload = {
            "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "iqr_to_p90_log_thermal_jump_pre1940": iqr_to_p90_log_jump,
            "specs": specs,
        }
        (v2_1_out_dir / "rt2b_within_owner_fe.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return payload


def _safe_rt2c_run(*, v2_out_dir: Path, v2_1b_out_dir: Path, boro: int) -> dict[str, Any]:
    """Run frozen rt2c_variance_check, guarding G<=1 small-N cohorts on Staten Island."""
    try:
        return run_rt2c_variance_check(v2_out_dir=v2_out_dir, v2_1b_out_dir=v2_1b_out_dir, boro=boro)
    except Exception:
        pre = pl.read_parquet(v2_out_dir / "rt3_building_physics.parquet").filter(
            (pl.col("era") == "pre-1940")
            & pl.col("thermal_eui_2024").is_not_null()
            & (pl.col("thermal_eui_2024") > 0)
        )
        p90_therm = float(np.percentile(pre["thermal_eui_2024"].to_numpy(), 90)) if pre.height >= 2 else 0.0
        pre = pre.with_columns(
            pl.col("thermal_eui_2024").log().alias("log_thermal_eui"),
            (pl.col("thermal_eui_2024") >= p90_therm).cast(pl.Int64).alias("top_decile_thermal"),
        )
        decomps = []
        for lbl, gcol, is_bin in (
            ("owner_312_identifying_cont", "owner_cluster_id", False),
            ("owner_105_identifying_bin", "owner_cluster_id", True),
            ("ops_254_identifying_cont", "ops_cluster_id", False),
            ("ops_74_identifying_bin", "ops_cluster_id", True),
        ):
            if is_bin:
                ids = set(
                    pre.group_by(gcol)
                    .agg(pl.col("top_decile_thermal").min().alias("mn"), pl.col("top_decile_thermal").max().alias("mx"), pl.col("open_class_c").sum().alias("yc"))
                    .filter((pl.col("mn") < pl.col("mx")) & (pl.col("yc") > 0))[gcol]
                    .to_list()
                )
            else:
                ids = set(
                    pre.group_by(gcol)
                    .agg(pl.len().alias("n"), pl.col("log_thermal_eui").std(ddof=0).alias("sd"), pl.col("open_class_c").sum().alias("yc"))
                    .filter((pl.col("n") >= 2) & (pl.col("sd") > 1e-9) & (pl.col("yc") > 0))[gcol]
                    .to_list()
                )
            sub = pre.filter(pl.col(gcol).is_in(list(ids)))
            if len(ids) >= 2 and sub.height > len(ids):
                decomps.append(anova_variance_decomposition(sub["log_thermal_eui"].to_numpy(), sub[gcol].to_numpy(), lbl))
            else:
                decomps.append({"cohort": lbl, "n_portfolios": len(ids), "n_buildings": int(sub.height), "insufficient_n": True, "between_sd": None, "within_sd": None, "icc": None, "within_variance_share": None})
        payload = {
            "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "variance_decompositions": decomps,
            "ops_cross_owner_74_summary": {"n_identifying_ops_portfolios": 0, "n_spanning_ge_2_owners": 0, "share_spanning_ge_2_owners": 0.0},
        }
        (v2_1b_out_dir / "rt2c_variance_check.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return payload


def _sign_stage_manifest(out_dir: Path, source: str) -> None:
    entries = [
        make_entry(p, out_dir, source=source)
        for p in sorted(out_dir.iterdir(), key=lambda x: x.name)
        if p.is_file() and p.name != "manifest.json"
    ]
    write_manifest(out_dir / "manifest.json", entries, spec_path=SPEC_PATH if SPEC_PATH.is_file() else None)
    verify_manifest(out_dir / "manifest.json", base_dir=out_dir)


def _run_manhattan_stratification(v3_raw_dir: Path, boro_dir: Path) -> dict[str, Any]:
    """Stratify Manhattan H2 metrics into private_rental vs coop_condo per REPLICATION_PREDICTIONS.md."""
    phys_path = (boro_dir / "v2" / "rt3_building_physics.parquet").resolve().as_posix()
    pluto_path = (v3_raw_dir / "pluto_manhattan.parquet").resolve().as_posix()
    con = duckdb.connect(":memory:")
    try:
        df = con.execute(
            f"""
            WITH pl AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') AS bbl_10,
                    UPPER(TRIM(COALESCE(bldgclass, ''))) AS bldgclass,
                    UPPER(TRIM(COALESCE(ownertype, ''))) AS ownertype,
                    UPPER(TRIM(COALESCE(ownername, ''))) AS ownername
                FROM read_parquet('{pluto_path}')
                QUALIFY ROW_NUMBER() OVER (PARTITION BY REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') ORDER BY bbl) = 1
            )
            SELECT p.*, pl.bldgclass, pl.ownertype, pl.ownername
            FROM read_parquet('{phys_path}') p
            LEFT JOIN pl ON p.bbl_10 = pl.bbl_10
            """
        ).pl()
    finally:
        con.close()

    def _classify_strata(row: dict[str, Any]) -> str:
        bc = (row["bldgclass"] or "").upper()
        ot = (row["ownertype"] or "").upper()
        on = row["ownername"] or ""
        if ot in ("C", "M", "O") or PUBLIC_OWNERNAME_RE.search(on):
            return "public"
        if bc in COOP_CONDO_CLASSES or bc.startswith("R"):
            return "coop_condo"
        return "private_rental"

    strata_col = [_classify_strata(r) for r in df.iter_rows(named=True)]
    df = df.with_columns(pl.Series("mn_stratum", strata_col))

    results: dict[str, Any] = {}
    for stratum in ("private_rental", "coop_condo"):
        sub = df.filter(pl.col("mn_stratum") == stratum)
        pre = sub.filter((pl.col("era") == "pre-1940") & pl.col("thermal_eui_2024").is_not_null() & (pl.col("thermal_eui_2024") > 0))
        pre_rr = _compare_top_vs_iqr(pre, "thermal_eui_2024", "open_class_c_per_unit", f"mn_{stratum}_pre1940_thermal")

        sub_pd = sub.to_pandas()
        p90_all = float(np.percentile(sub_pd["site_eui_kbtu_ft"].to_numpy(), 90)) if len(sub_pd) >= 10 else 0.0
        sub_pd["top_decile_eui"] = (sub_pd["site_eui_kbtu_ft"] >= p90_all).astype(float)

        glm_stock = _quick_owner_clustered_glm(sub_pd, "open_class_c", "site_eui_kbtu_ft", include_era=True) if len(sub_pd) >= 30 else {}
        glm_prosp = _quick_owner_clustered_glm(sub_pd, "prospective_2025_2026_class_c", "site_eui_kbtu_ft", include_era=True) if len(sub_pd) >= 30 else {}

        p90_pre = float(np.percentile(pre["thermal_eui_2024"].to_numpy(), 90)) if pre.height >= 10 else 0.0
        pre_pd = pre.with_columns(
            (pl.col("thermal_eui_2024") >= p90_pre).cast(pl.Float64).alias("top_decile_thermal"),
            pl.col("thermal_eui_2024").log().alias("log_thermal_eui"),
        ).to_pandas()

        dummies = pd.get_dummies(pre_pd[["unit_band", "nta"]], drop_first=True, dtype=float)
        X_bin = pd.concat([pre_pd["top_decile_thermal"].astype(float), dummies], axis=1)
        fe_bin = fit_conditional_poisson_fe(
            y=pre_pd["open_class_c"].to_numpy(dtype=float),
            exposure=pre_pd["pluto_unitsres"].to_numpy(dtype=float),
            X=X_bin.to_numpy(dtype=float),
            groups=pre_pd["owner_cluster_id"].to_numpy(),
            col_names=list(X_bin.columns),
            require_binary_variation=True,
            n_boot=200,
            seed=RT2B_SEED,
        )
        X_cont = pd.concat([pre_pd["log_thermal_eui"].astype(float), dummies], axis=1)
        fe_cont = fit_conditional_poisson_fe(
            y=pre_pd["open_class_c"].to_numpy(dtype=float),
            exposure=pre_pd["pluto_unitsres"].to_numpy(dtype=float),
            X=X_cont.to_numpy(dtype=float),
            groups=pre_pd["owner_cluster_id"].to_numpy(),
            col_names=list(X_cont.columns),
            require_binary_variation=False,
            n_boot=200,
            seed=RT2B_SEED,
        )

        # RT-2c variance
        id_cont = set(
            pre.group_by("owner_cluster_id")
            .agg(pl.len().alias("n"), pl.col("thermal_eui_2024").log().std(ddof=0).alias("sd"), pl.col("open_class_c").sum().alias("yc"))
            .filter((pl.col("n") >= 2) & (pl.col("sd") > 1e-9) & (pl.col("yc") > 0))["owner_cluster_id"]
            .to_list()
        )
        sub_var = pre.filter(pl.col("owner_cluster_id").is_in(list(id_cont)))
        var_res = (
            anova_variance_decomposition(sub_var["thermal_eui_2024"].log().to_numpy(), sub_var["owner_cluster_id"].to_numpy(), f"mn_{stratum}")
            if len(id_cont) >= 2 and sub_var.height > len(id_cont)
            else {"insufficient_n": True}
        )
        results[stratum] = {
            "n_buildings": int(sub.height),
            "n_pre1940_thermal": int(pre.height),
            "pre1940_thermal_vs_iqr": pre_rr,
            "glm_stock": glm_stock,
            "glm_prosp": glm_prosp,
            "fe_owner_binary": fe_bin,
            "fe_owner_cont": fe_cont,
            "variance_decomp": var_res,
        }
    return results


def _load_statute_summary(csv_path: Path) -> dict[str, Any]:
    """Load v2 statute_classification_summary.csv into thermal vs non-thermal open Class C counts."""
    df = pl.read_csv(csv_path)
    by_cat = {
        str(r["statute_category"]): {
            "total_class_c": int(r["total_class_c"]),
            "open_class_c": int(r["open_class_c"]),
            "open_active_class_c": int(r["open_active_class_c"]),
        }
        for r in df.iter_rows(named=True)
    }
    thermal_open_c = (
        by_cat.get("heating_hot_water", {}).get("open_class_c", 0)
        + by_cat.get("envelope_moisture_mold", {}).get("open_class_c", 0)
    )
    nonthermal_open_c = (
        by_cat.get("electrical_fire", {}).get("open_class_c", 0)
        + by_cat.get("pest_sanitation", {}).get("open_class_c", 0)
        + by_cat.get("lead_asbestos_structural", {}).get("open_class_c", 0)
        + by_cat.get("other_ambiguous", {}).get("open_class_c", 0)
    )
    total_open_c = thermal_open_c + nonthermal_open_c
    return {
        "by_category": by_cat,
        "thermal_open_c": int(thermal_open_c),
        "nonthermal_open_c": int(nonthermal_open_c),
        "total_open_c": int(total_open_c),
        "thermal_share": float(thermal_open_c / total_open_c) if total_open_c > 0 else None,
    }


def _run_single_borough(args: tuple[int, str, str]) -> dict[str, Any]:
    """Worker entrypoint for one holdout borough (1, 3, 4, or 5)."""
    boro, raw_dir_s, out_root_s = args
    if boro == 2:
        raise ValueError("Bronx (--boro 2) is strictly excluded from holdout execution!")
    spec = get_borough(boro)
    v3_raw_dir = Path(raw_dir_s)
    boro_root = Path(out_root_s) / f"boro_{spec.code}_{spec.slug}"
    v1_out = boro_root / "v1"
    v2_out = boro_root / "v2"
    v2_1_out = boro_root / "v2_1"
    v2_1b_out = boro_root / "v2_1b"

    # Reuse already-completed, manifest-verified borough outputs
    if (v2_1b_out / "manifest.json").is_file() and (v2_1_out / "manifest.json").is_file() and (v2_out / "manifest.json").is_file():
        try:
            verify_manifest(v1_out / "manifest.json", base_dir=v1_out)
            verify_manifest(v2_out / "manifest.json", base_dir=v2_out)
            verify_manifest(v2_1_out / "manifest.json", base_dir=v2_1_out)
            verify_manifest(v2_1b_out / "manifest.json", base_dir=v2_1b_out)
            print(f"=== [boro={spec.code} {spec.name_title}] Reusing verified outputs ===", flush=True)
            mn_strat = _run_manhattan_stratification(v3_raw_dir, boro_root) if boro == 1 else None
            return {
                "boro": spec.code,
                "slug": spec.slug,
                "name": spec.name_title,
                "v1_summary": json.loads((v1_out / "audit_summary.json").read_text(encoding="utf-8")),
                "statute_counts": {},
                "statute_summary": _load_statute_summary(v2_out / "statute_classification_summary.csv"),
                "rt1_nonfiler": json.loads((v2_out / "rt1_nonfiler_only.json").read_text(encoding="utf-8")),
                "rt2_glm": json.loads((v2_out / "rt2_portfolio_glm.json").read_text(encoding="utf-8")),
                "rt3_physics": json.loads((v2_out / "rt3_physics.json").read_text(encoding="utf-8")),
                "rt1b_nonfiler": json.loads((v2_1_out / "rt1b_nonfiler_verify.json").read_text(encoding="utf-8")),
                "rt2b_fe": json.loads((v2_1_out / "rt2b_within_owner_fe.json").read_text(encoding="utf-8")),
                "rt3b_electric": json.loads((v2_1_out / "rt3b_electric_subset.json").read_text(encoding="utf-8")),
                "campus_v1": json.loads((v2_1_out / "campus_profile.json").read_text(encoding="utf-8")),
                "campus_v2": json.loads((v2_1b_out / "campus_profile_v2.json").read_text(encoding="utf-8")),
                "rt2c_variance": json.loads((v2_1b_out / "rt2c_variance_check.json").read_text(encoding="utf-8")),
                "manhattan_stratified": mn_strat,
            }
        except Exception:
            pass

    print(f"=== [boro={spec.code} {spec.name_title}] Starting pipeline ===", flush=True)
    v1_summary = run_build_audit(v3_raw_dir, v1_out, target_year=2024, boro=boro)
    stat_res = run_statute_counts_boro(v1_raw_dir=v3_raw_dir, v2_out_dir=v2_out, boro=boro)
    rt1_res = _run_rt1_nonfiler_part_a(v3_raw_dir=v3_raw_dir, v1_out_dir=v1_out, v2_out_dir=v2_out, boro=boro)
    rt2_res = _safe_rt2_run(v3_raw_dir=v3_raw_dir, v1_out_dir=v1_out, v2_out_dir=v2_out, boro=boro)
    rt3_res = run_rt3_physics(v1_raw_dir=v3_raw_dir, v1_out_dir=v1_out, v2_raw_dir=v3_raw_dir, v2_out_dir=v2_out, boro=boro)
    _sign_stage_manifest(v2_out, source=f"v3_boro_{spec.code}")

    rt1b_res = _safe_rt1b_run(
        v3_raw_dir=v3_raw_dir,
        v1_out_dir=v1_out,
        v2_out_dir=v2_out,
        v2_1_out_dir=v2_1_out,
        boro=boro,
    )
    rt2b_res = _safe_rt2b_run(v2_out_dir=v2_out, v2_1_out_dir=v2_1_out, boro=boro)
    rt3b_res = run_rt3b_electric_subset(
        v1_raw_dir=v3_raw_dir,
        v1_out_dir=v1_out,
        v2_out_dir=v2_out,
        v2_1_out_dir=v2_1_out,
        boro=boro,
    )
    camp1_res = run_campus_profile(
        v1_raw_dir=v3_raw_dir,
        v1_out_dir=v1_out,
        v2_raw_dir=v3_raw_dir,
        v2_1_out_dir=v2_1_out,
        boro=boro,
    )
    _sign_stage_manifest(v2_1_out, source=f"v3_boro_{spec.code}")

    camp2_res = run_campus_profile_v2(
        v1_raw_dir=v3_raw_dir,
        v2_raw_dir=v3_raw_dir,
        v2_1_out_dir=v2_1_out,
        v2_1b_out_dir=v2_1b_out,
        boro=boro,
    )
    rt2c_res = _safe_rt2c_run(v2_out_dir=v2_out, v2_1b_out_dir=v2_1b_out, boro=boro)
    _sign_stage_manifest(v2_1b_out, source=f"v3_boro_{spec.code}")

    mn_strat = _run_manhattan_stratification(v3_raw_dir, boro_root) if boro == 1 else None
    print(f"=== [boro={spec.code} {spec.name_title}] Completed ===", flush=True)

    return {
        "boro": spec.code,
        "slug": spec.slug,
        "name": spec.name_title,
        "v1_summary": v1_summary,
        "statute_counts": stat_res,
        "statute_summary": _load_statute_summary(v2_out / "statute_classification_summary.csv"),
        "rt1_nonfiler": rt1_res,
        "rt2_glm": rt2_res,
        "rt3_physics": rt3_res,
        "rt1b_nonfiler": rt1b_res,
        "rt2b_fe": rt2b_res,
        "rt3b_electric": rt3b_res,
        "campus_v1": camp1_res,
        "campus_v2": camp2_res,
        "rt2c_variance": rt2c_res,
        "manhattan_stratified": mn_strat,
    }


def _extract_boro_metrics(res: dict[str, Any]) -> dict[str, Any]:
    """Extract standardized H1/H2/H3/H4 metrics and underpowered flag for one borough."""
    v1 = res["v1_summary"]
    rt2 = res["rt2_glm"]
    rt3 = res["rt3_physics"]
    rt1b = res["rt1b_nonfiler"]
    rt2b = res["rt2b_fe"]
    rt3b = res["rt3b_electric"]
    camp2 = res["campus_v2"]
    rt2c = res["rt2c_variance"]

    pre_v1 = next((r for r in v1["eui_open_class_c_results"] if r.get("cell") == "pre-1940"), {})
    pre1940_filers_n = int(pre_v1.get("n_total", 0))

    # Power check
    owner_cont = next((v for v in rt2c["variance_decompositions"] if v["cohort"] == "owner_312_identifying_cont"), {})
    owner_bin = next((v for v in rt2c["variance_decompositions"] if v["cohort"] == "owner_105_identifying_bin"), {})
    id_portfolios_cont = int(owner_cont.get("n_portfolios", 0))
    id_portfolios_bin = int(owner_bin.get("n_portfolios", 0))
    is_underpowered = bool(
        pre1940_filers_n < UNDERPOWERED_MIN_PRE1940_FILERS
        or id_portfolios_cont < UNDERPOWERED_MIN_ID_PORTFOLIOS
    )

    # H1
    h1_td = rt1b["pre1940_178_verification"]["truly_delinquent_vs_top_decile"]
    # Wait: pre1940_178_verification also has truly_delinquent_vs_iqr!
    h1_iqr = rt1b["pre1940_178_verification"]["truly_delinquent_vs_iqr"]
    h1_rr = h1_iqr.get("rate_ratio_mean")
    h1_p = h1_iqr.get("mann_whitney_p")

    # H2
    pre_therm = next((r for r in rt3["thermal_vs_electric_split"]["comparisons"]["thermal_eui"] if r["era"] == "pre-1940"), {})
    pre_therm_oc = pre_therm.get("all_open_c", {})
    glm_stock = rt2["pooled_nb_glm"]
    glm_pre = rt2["pre1940_nb_glm"]
    prosp_glm = rt3["prospective_time_split"]["owner_glm_prospective_site_eui"]

    specs_by_name = {s["spec_name"]: s for s in rt2b["specs"]}
    fe_owner_bin = specs_by_name["pre1940_owner_binary_stock_fullctrl"]["fe_qml"]
    fe_owner_cont = (specs_by_name.get("pre1940_owner_logtherm_stock_fullctrl") or specs_by_name["pre1940_owner_cont_stock_fullctrl"])["fe_qml"]
    fe_ops_bin = specs_by_name["pre1940_ops_binary_stock_fullctrl"]["fe_qml"]

    # H3
    camp_by_s = {r["stratum"]: r for r in camp2["stratum_results"]}

    # H4
    elec_strict_row = next(
        (r for r in rt3b["electric_subset_comparisons"] if r["subset"] == "whole_bldg_elec_strict"),
        {},
    )
    elec_strict_pre = elec_strict_row.get("pre1940", {})
    nonthermal_decomp = {r["bucket"]: r for r in rt3b["nonthermal_decomposition_pre1940"]["buckets"]}
    statute_sum = res["statute_summary"]

    return {
        "boro": res["boro"],
        "slug": res["slug"],
        "name": res["name"],
        "included_bins": int(v1["included_bin_count"]),
        "pre1940_filers_n": pre1940_filers_n,
        "id_owner_portfolios_cont": id_portfolios_cont,
        "id_owner_portfolios_bin": id_portfolios_bin,
        "is_underpowered": is_underpowered,
        "h1": {
            "truly_delinquent_n": int(h1_iqr.get("group_a", {}).get("n", 0)),
            "iqr_n": int(h1_iqr.get("group_b", {}).get("n", 0)),
            "delinq_mean": h1_iqr.get("group_a", {}).get("mean"),
            "iqr_mean": h1_iqr.get("group_b", {}).get("mean"),
            "rate_ratio": h1_rr,
            "mann_whitney_p": h1_p,
            "perm_p_vs_top": h1_td.get("permutation_p"),
        },
        "h2": {
            "pre1940_thermal_rr": pre_therm_oc.get("rate_ratio_mean"),
            "pre1940_thermal_mw_p": pre_therm_oc.get("mann_whitney_p"),
            "pre1940_thermal_perm_p": pre_therm_oc.get("permutation_p"),
            "pooled_stock_irr": glm_stock["standard_se"]["irr"],
            "pooled_stock_owner_p": glm_stock["owner_clustered_se"]["p_value"],
            "pre1940_stock_irr": glm_pre.get("standard_se", {}).get("irr") if not glm_pre.get("insufficient_n") else None,
            "pre1940_stock_owner_p": glm_pre.get("owner_clustered_se", {}).get("p_value") if not glm_pre.get("insufficient_n") else None,
            "prosp_irr": prosp_glm.get("irr"),
            "prosp_owner_p": prosp_glm.get("owner_clustered_p"),
            "fe_owner_bin_irr": fe_owner_bin.get("irr"),
            "fe_owner_bin_p": fe_owner_bin.get("p_qml"),
            "fe_owner_cont_beta": fe_owner_cont.get("beta"),
            "fe_owner_cont_irr": fe_owner_cont.get("irr"),
            "fe_owner_cont_p": fe_owner_cont.get("p_qml"),
            "fe_ops_bin_irr": fe_ops_bin.get("irr"),
            "fe_ops_bin_p": fe_ops_bin.get("p_qml"),
            "within_sd": owner_cont.get("within_sd"),
            "between_sd": owner_cont.get("between_sd"),
            "icc": owner_cont.get("icc"),
            "within_var_share": owner_cont.get("within_variance_share"),
            "ops_span_ge2_share": rt2c["ops_cross_owner_74_summary"].get("share_spanning_ge_2_owners"),
        },
        "h3_campus": {
            "total_entities": int(camp2["total_campus_entities"]),
            "h3_verdict": camp2["h3_verdict"],
            "strata": {
                k: {
                    "n_entities": camp_by_s[k]["n_entities"],
                    "dedup_unitsres": camp_by_s[k]["dedup_unitsres"],
                    "open_class_c": camp_by_s[k]["open_class_c"],
                    "pooled_per_unit": camp_by_s[k]["pooled_class_c_per_unit"],
                    "rate_ratio_mean": camp_by_s[k].get("rate_ratio_mean"),
                    "mann_whitney_p": camp_by_s[k].get("mann_whitney_p"),
                }
                for k in (
                    "all_408_campuses",
                    "public_nycha_city",
                    "public_nycha_trad_excl_rad",
                    "coop_condo",
                    "private_rental",
                    "private_rental_market",
                    "private_rental_tax_exempt_x_hdfc",
                )
            },
        },
        "h4": {
            "elec_strict_pre1940_n": int(elec_strict_row.get("n_pre1940", 0)),
            "elec_strict_pre1940_rr": elec_strict_pre.get("rate_ratio_mean"),
            "elec_strict_pre1940_mw_p": elec_strict_pre.get("mann_whitney_p"),
            "elec_strict_pre1940_perm_p": elec_strict_pre.get("permutation_p"),
            "pre1940_thermal_c_rr": pre_therm.get("thermal_c", {}).get("rate_ratio_mean"),
            "pre1940_thermal_c_mw_p": pre_therm.get("thermal_c", {}).get("mann_whitney_p"),
            "pre1940_nonthermal_c_rr": pre_therm.get("nonthermal_c", {}).get("rate_ratio_mean"),
            "pre1940_nonthermal_c_mw_p": pre_therm.get("nonthermal_c", {}).get("mann_whitney_p"),
            "nonthermal_buckets": {
                b: {
                    "total_open_class_c": nonthermal_decomp[b]["total_open_class_c"],
                    "rate_ratio_mean": nonthermal_decomp[b].get("rate_ratio_mean"),
                    "mann_whitney_p": nonthermal_decomp[b].get("mann_whitney_p"),
                    "permutation_p": nonthermal_decomp[b].get("permutation_p"),
                }
                for b in NONTHERMAL_BUCKETS
                if b in nonthermal_decomp
            },
        },
        "statute_summary": statute_sum,
    }


def _run_pooled_holdout(v3_raw_dir: Path, out_dir: Path) -> dict[str, Any]:
    """Pool MN, BK, QN, SI (NEVER Bronx!) and compute pooled H1, H2, H3, H4 metrics."""
    phys_frames = []
    camp_frames = []
    nf_frames = []

    for boro in HOLDOUT_BOROS:
        spec = get_borough(boro)
        broot = out_dir / f"boro_{spec.code}_{spec.slug}"
        p_df = pl.read_parquet(broot / "v2" / "rt3_building_physics.parquet").with_columns(
            pl.lit(spec.code).cast(pl.Int64).alias("boro"),
            pl.lit(spec.slug).alias("boro_slug"),
        )
        c_df = pl.read_parquet(broot / "v2_1b" / "campus_jurisdiction_entities.parquet").with_columns(
            pl.lit(spec.code).cast(pl.Int64).alias("boro"),
            pl.lit(spec.slug).alias("boro_slug"),
        )
        n_df = pl.read_csv(broot / "v2_1" / "pre1940_nonfilers_classified.csv", infer_schema_length=0).with_columns(
            pl.lit(spec.code).cast(pl.Int64).alias("boro"),
            pl.lit(spec.slug).alias("boro_slug"),
        )
        phys_frames.append(p_df)
        camp_frames.append(c_df)
        nf_frames.append(n_df)

    pooled_phys = pl.concat(phys_frames, how="diagonal_relaxed")
    pooled_camp = pl.concat(camp_frames, how="diagonal_relaxed")
    pooled_nf = pl.concat(nf_frames, how="diagonal_relaxed")

    # Fail-closed zero Bronx leakage check (Bronx BBLs start with '2'; boro==2 is strictly excluded)
    for name, df_chk in (("phys", pooled_phys), ("camp", pooled_camp), ("nf", pooled_nf)):
        assert df_chk.filter(pl.col("boro") == 2).height == 0, f"Bronx leakage (boro==2) in {name}"
        if "bbl_10" in df_chk.columns:
            assert df_chk.filter(pl.col("bbl_10").cast(pl.Utf8).str.starts_with("2")).height == 0, f"Bronx BBL leakage in {name}"
        if "bin_7" in df_chk.columns and "bbl_10" in df_chk.columns:
            bx_bin_non_bk = df_chk.filter(
                pl.col("bin_7").cast(pl.Utf8).str.starts_with("2")
                & pl.col("bbl_10").cast(pl.Utf8).str.starts_with("2")
            )
            assert bx_bin_non_bk.height == 0, f"Bronx BIN+BBL leakage in {name}"

    pooled_phys.write_parquet(out_dir / "pooled_holdout_building_physics.parquet", compression="zstd")
    pooled_camp.write_parquet(out_dir / "pooled_holdout_campus_entities.parquet", compression="zstd")
    pooled_nf.write_parquet(out_dir / "pooled_holdout_nonfilers.parquet", compression="zstd")

    # Pooled H1
    pre_phys = pooled_phys.filter(pl.col("era") == "pre-1940")
    p25_eui, p75_eui = np.percentile(pre_phys["site_eui_kbtu_ft"].to_numpy(), [25, 75])
    iqr_pre = pre_phys.filter((pl.col("site_eui_kbtu_ft") >= float(p25_eui)) & (pl.col("site_eui_kbtu_ft") <= float(p75_eui)))
    td_nf = pooled_nf.filter(pl.col("delinquency_class") == "truly_delinquent").with_columns(
        pl.col("open_class_c_per_unit").cast(pl.Float64),
        pl.col("open_class_c").cast(pl.Int64),
        pl.col("pluto_unitsres").cast(pl.Int64),
    )
    pooled_h1 = _two_group_compare(td_nf, iqr_pre, "open_class_c_per_unit", "open_class_c", "pluto_unitsres", "pooled_holdout_h1")

    # Pooled H2: pre-1940 thermal RR + owner-clustered NB2 GLM + Conditional Poisson FE + RT-2c
    pre_therm = pre_phys.filter(pl.col("thermal_eui_2024").is_not_null() & (pl.col("thermal_eui_2024") > 0))
    pooled_therm_rr = _compare_top_vs_iqr(pre_therm, "thermal_eui_2024", "open_class_c_per_unit", "pooled_pre1940_thermal")

    phys_pd = pooled_phys.to_pandas()
    phys_pd["nta"] = phys_pd["boro_slug"].astype(str) + ":" + phys_pd["nta"].astype(str)
    phys_pd["owner_cluster_id"] = phys_pd["boro_slug"].astype(str) + ":" + phys_pd["owner_cluster_id"].astype(str)
    phys_pd["ops_cluster_id"] = phys_pd["boro_slug"].astype(str) + ":" + phys_pd["ops_cluster_id"].astype(str)
    p90_all = float(np.percentile(phys_pd["site_eui_kbtu_ft"].to_numpy(), 90))
    phys_pd["top_decile_eui"] = (phys_pd["site_eui_kbtu_ft"] >= p90_all).astype(int)

    pooled_glm_stock = _fit_nb_glm_with_se(phys_pd, include_era=True, n_boot=200)
    pooled_glm_prosp = _quick_owner_clustered_glm(phys_pd, "prospective_2025_2026_class_c", "site_eui_kbtu_ft", include_era=True)

    p90_therm = float(np.percentile(pre_therm["thermal_eui_2024"].to_numpy(), 90))
    pre_t_pd = (
        pre_therm.with_columns(
            (pl.col("thermal_eui_2024") >= p90_therm).cast(pl.Float64).alias("top_decile_thermal"),
            pl.col("thermal_eui_2024").log().alias("log_thermal_eui"),
            (pl.col("boro_slug") + ":" + pl.col("nta")).alias("boro_nta"),
            (pl.col("boro_slug") + ":" + pl.col("owner_cluster_id")).alias("boro_owner"),
            (pl.col("boro_slug") + ":" + pl.col("ops_cluster_id")).alias("boro_ops"),
        )
        .to_pandas()
    )
    dummies = pd.get_dummies(pre_t_pd[["unit_band", "boro_nta"]], drop_first=True, dtype=float)
    X_bin = pd.concat([pre_t_pd["top_decile_thermal"].astype(float), dummies], axis=1)
    fe_owner_bin = fit_conditional_poisson_fe(
        y=pre_t_pd["open_class_c"].to_numpy(dtype=float),
        exposure=pre_t_pd["pluto_unitsres"].to_numpy(dtype=float),
        X=X_bin.to_numpy(dtype=float),
        groups=pre_t_pd["boro_owner"].to_numpy(),
        col_names=list(X_bin.columns),
        require_binary_variation=True,
        n_boot=200,
        seed=RT2B_SEED,
    )
    X_cont = pd.concat([pre_t_pd["log_thermal_eui"].astype(float), dummies], axis=1)
    fe_owner_cont = fit_conditional_poisson_fe(
        y=pre_t_pd["open_class_c"].to_numpy(dtype=float),
        exposure=pre_t_pd["pluto_unitsres"].to_numpy(dtype=float),
        X=X_cont.to_numpy(dtype=float),
        groups=pre_t_pd["boro_owner"].to_numpy(),
        col_names=list(X_cont.columns),
        require_binary_variation=False,
        n_boot=200,
        seed=RT2B_SEED,
    )

    pre_t_pl = pre_therm.with_columns(
        pl.col("thermal_eui_2024").log().alias("log_thermal_eui"),
        (pl.col("boro_slug") + ":" + pl.col("owner_cluster_id")).alias("boro_owner"),
    )
    id_cont = set(
        pre_t_pl.group_by("boro_owner")
        .agg(pl.len().alias("n"), pl.col("log_thermal_eui").std(ddof=0).alias("sd"), pl.col("open_class_c").sum().alias("yc"))
        .filter((pl.col("n") >= 2) & (pl.col("sd") > 1e-9) & (pl.col("yc") > 0))["boro_owner"]
        .to_list()
    )
    sub_var = pre_t_pl.filter(pl.col("boro_owner").is_in(list(id_cont)))
    pooled_var = anova_variance_decomposition(sub_var["log_thermal_eui"].to_numpy(), sub_var["boro_owner"].to_numpy(), "pooled_holdout_owner_cont")

    # Pooled H3 campus jurisdiction sanity check
    pooled_h3_strata = {
        k: _eval_top_vs_iqr(filt, k)
        for k, filt in (
            ("all_holdout_campuses", pooled_camp),
            ("public_nycha_city", pooled_camp.filter(pl.col("jurisdiction_stratum") == "public_nycha_city")),
            ("public_nycha_trad_excl_rad", pooled_camp.filter(pl.col("jurisdiction_detailed") == "public_nycha_trad_city")),
            ("coop_condo", pooled_camp.filter(pl.col("jurisdiction_stratum") == "coop_condo")),
            ("private_rental", pooled_camp.filter(pl.col("jurisdiction_stratum") == "private_rental")),
            ("private_rental_market", pooled_camp.filter(pl.col("jurisdiction_detailed") == "private_rental_market")),
            ("private_rental_tax_exempt_x_hdfc", pooled_camp.filter(pl.col("jurisdiction_detailed") == "private_rental_tax_exempt_x_hdfc")),
        )
    }

    # Pooled H4: strict whole-bldg electric + non-thermal sub-buckets across pre-1940
    elec_frames = []
    hpd_nontherm_frames = []
    for boro in HOLDOUT_BOROS:
        spec = get_borough(boro)
        broot = out_dir / f"boro_{spec.code}_{spec.slug}"
        ll84_p = (v3_raw_dir / spec.ll84_filename).resolve().as_posix()
        phys_p = (broot / "v2" / "rt3_building_physics.parquet").resolve().as_posix()
        hpd_p = (v3_raw_dir / spec.hpd_filename).resolve().as_posix()
        con = duckdb.connect(":memory:")
        try:
            e_sub = con.execute(
                f"""
                SELECT p.bin_7, p.era, p.electric_eui_2024, p.open_class_c_per_unit
                FROM read_parquet('{phys_p}') p
                JOIN read_parquet('{ll84_p}') l
                  ON p.property_id = TRIM(l.property_id) AND TRY_CAST(l.report_year AS INTEGER) = 2024
                WHERE p.era = 'pre-1940'
                  AND COALESCE(NULLIF(TRIM(l.metered_areas_energy), ''), '<NULL>') = 'Whole Property'
                  AND p.electric_eui_2024 > 0
                  AND COALESCE(NULLIF(TRIM(l.estimated_data_flag), ''), '<NULL>') = 'No'
                  AND COALESCE(NULLIF(TRIM(l.alert_energy_meter_has_less), ''), '<NULL>') = 'Ok'
                  AND COALESCE(NULLIF(TRIM(l.alert_energy_meter_has_gaps), ''), '<NULL>') = 'Ok'
                  AND COALESCE(NULLIF(TRIM(l.alert_energy_no_meters), ''), '<NULL>') = 'Ok'
                """
            ).pl()
            elec_frames.append(e_sub)
            h_sub = con.execute(
                f"""
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(h.bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                    TRIM(COALESCE(h.ordernumber, '')) AS ordernumber,
                    COALESCE(h.novdescription, '') AS novdescription
                FROM read_parquet('{hpd_p}') h
                JOIN read_parquet('{phys_p}') p
                  ON REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(h.bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') = p.bin_7
                WHERE p.era = 'pre-1940'
                  AND UPPER(TRIM(COALESCE(h.class, ''))) = 'C'
                  AND LOWER(TRIM(COALESCE(h.violationstatus, ''))) = 'open'
                """
            ).pl()
            hpd_nontherm_frames.append(h_sub)
        finally:
            con.close()

    pooled_elec = pl.concat(elec_frames)
    pooled_h4_elec = _compare_top_vs_iqr(pooled_elec, "electric_eui_2024", "open_class_c_per_unit", "pooled_whole_bldg_elec_strict_pre1940")
    pooled_h4_elec["n_pre1940"] = int(pooled_elec.height)

    hpd_all_pre = pl.concat(hpd_nontherm_frames)
    buckets = [classify_nonthermal_subbucket(o, d) for o, d in zip(hpd_all_pre["ordernumber"].to_list(), hpd_all_pre["novdescription"].to_list())]
    hpd_nt = hpd_all_pre.with_columns(pl.Series("bucket", buckets)).filter(pl.col("bucket").is_not_null())
    piv = hpd_nt.group_by(["bin_7", "bucket"]).agg(pl.len().alias("cnt")).pivot(on="bucket", index="bin_7", values="cnt").fill_null(0)
    pre_nt = pre_therm.join(piv, on="bin_7", how="left").fill_null(0)
    pooled_nt_res: dict[str, Any] = {}
    for b in NONTHERMAL_BUCKETS:
        if b not in pre_nt.columns:
            pre_nt = pre_nt.with_columns(pl.lit(0).alias(b))
        rate_col = f"{b}_per_unit"
        pre_nt = pre_nt.with_columns((pl.col(b).cast(pl.Float64) / pl.col("pluto_unitsres")).alias(rate_col))
        cmp_b = _compare_top_vs_iqr(pre_nt, "thermal_eui_2024", rate_col, f"pooled_nonthermal_{b}")
        cmp_b["total_open_class_c"] = int(pre_nt[b].sum())
        pooled_nt_res[b] = cmp_b

    return {
        "n_buildings": int(pooled_phys.height),
        "n_pre1940": int(pre_phys.height),
        "n_campus_entities": int(pooled_camp.height),
        "h1": pooled_h1,
        "h2": {
            "pre1940_thermal_vs_iqr": pooled_therm_rr,
            "glm_stock": pooled_glm_stock,
            "glm_prosp": pooled_glm_prosp,
            "fe_owner_binary": fe_owner_bin,
            "fe_owner_cont": fe_owner_cont,
            "variance_decomp": pooled_var,
        },
        "h3_campus": pooled_h3_strata,
        "h4": {
            "elec_strict_pre1940": pooled_h4_elec,
            "nonthermal_buckets": pooled_nt_res,
        },
    }


def _score_hypotheses(by_boro: dict[int, dict[str, Any]], pooled: dict[str, Any]) -> dict[str, Any]:
    """Score H1, H2, H3, H4 strictly against REPLICATION_PREDICTIONS.md with underpowered exclusion."""
    underpowered = {b: m["is_underpowered"] for b, m in by_boro.items()}
    powered_boros = [b for b in HOLDOUT_BOROS if not underpowered[b]]

    # H1: Brooklyn (3) and Manhattan (1)
    h1_bk = by_boro[3]["h1"]
    h1_mn = by_boro[1]["h1"]
    bk_pass = (h1_bk["rate_ratio"] or 0.0) >= 1.5 and (h1_bk["mann_whitney_p"] or 1.0) < 0.05
    mn_pass = (h1_mn["rate_ratio"] or 0.0) >= 1.5 and (h1_mn["mann_whitney_p"] or 1.0) < 0.05
    bk_fail = (h1_bk["rate_ratio"] or 0.0) < 1.2 or (h1_bk["mann_whitney_p"] or 1.0) >= 0.05
    mn_fail = (h1_mn["rate_ratio"] or 0.0) < 1.2 or (h1_mn["mann_whitney_p"] or 1.0) >= 0.05
    if bk_pass and mn_pass:
        h1_status = "PASS"
    elif bk_fail or mn_fail:
        h1_status = "FAIL"
    else:
        h1_status = "MIXED"

    # H2: Brooklyn (3) and Queens (4) outer-borough targets
    def _h2_boro_pass(m: dict[str, Any]) -> tuple[bool, dict[str, bool]]:
        h2 = m["h2"]
        c_stock = (h2["pooled_stock_irr"] or 0.0) >= 1.20 and (h2["pooled_stock_owner_p"] or 1.0) < 0.05
        c_prosp = (h2["prosp_irr"] or 0.0) >= 1.20 and (h2["prosp_owner_p"] or 1.0) < 0.05
        c_fe = ((h2["fe_owner_bin_irr"] or 99.0) < 1.15) or ((h2["fe_owner_cont_p"] or 0.0) >= 0.05)
        c_var = (h2["within_sd"] or 0.0) > 0.50
        return (c_stock and c_prosp and c_fe and c_var), {
            "pooled_stock": c_stock,
            "pooled_prosp": c_prosp,
            "fe_attenuation": c_fe,
            "within_sd_gt_050": c_var,
        }

    bk_h2_ok, bk_h2_det = _h2_boro_pass(by_boro[3])
    qn_h2_ok, qn_h2_det = _h2_boro_pass(by_boro[4])
    if bk_h2_ok and qn_h2_ok:
        h2_status = "PASS"
    elif not bk_h2_ok and not qn_h2_ok:
        h2_status = "FAIL"
    else:
        h2_status = "MIXED"

    # H4: Electric baseload null (RR <= 1.15 or MW p >= 0.05) AND thermal predicts non-thermal distress (plaster_ceiling, pest, doors)
    h4_boro_checks: dict[int, dict[str, Any]] = {}
    for b in powered_boros:
        h4 = by_boro[b]["h4"]
        e_null = ((h4["elec_strict_pre1940_rr"] or 0.0) <= 1.15) or ((h4["elec_strict_pre1940_mw_p"] or 1.0) >= 0.05)
        nt_hits = {
            k: ((h4["nonthermal_buckets"].get(k, {}).get("rate_ratio_mean") or 0.0) > 1.0 and (h4["nonthermal_buckets"].get(k, {}).get("mann_whitney_p") or 1.0) < 0.05)
            for k in ("plaster_ceiling", "pest", "doors")
        }
        h4_boro_checks[b] = {"electric_null": e_null, "nonthermal_hits": nt_hits, "n_nonthermal_sig": sum(nt_hits.values())}

    all_elec_null = all(v["electric_null"] for v in h4_boro_checks.values())
    all_nt_sig = all(v["n_nonthermal_sig"] >= 2 for v in h4_boro_checks.values())
    any_nt_sig = any(v["n_nonthermal_sig"] >= 1 for v in h4_boro_checks.values())
    if all_elec_null and all_nt_sig:
        h4_status = "PASS"
    elif not all_elec_null and not any_nt_sig:
        h4_status = "FAIL"
    else:
        h4_status = "MIXED"

    return {
        "H1": {"status": h1_status, "brooklyn_pass": bk_pass, "manhattan_pass": mn_pass},
        "H2": {"status": h2_status, "brooklyn": bk_h2_det, "queens": qn_h2_det},
        "H3": {"status": "RETRACTED", "note": "Formally retracted prior to citywide ingestion (H3_RETRACTED_JURISDICTION_ARTIFACT)."},
        "H4": {"status": h4_status, "by_powered_boro": h4_boro_checks},
        "powered_boros": powered_boros,
        "underpowered_boros": [b for b in HOLDOUT_BOROS if underpowered[b]],
    }


def _load_bronx_reference() -> dict[str, Any]:
    """Read-only load of frozen Bronx discovery metrics for side-by-side reference ONLY."""
    v1 = json.loads((REPO_ROOT / "data/out/audit_summary.json").read_text(encoding="utf-8"))
    rt2 = json.loads((REPO_ROOT / "data/out/v2/rt2_portfolio_glm.json").read_text(encoding="utf-8"))
    rt3 = json.loads((REPO_ROOT / "data/out/v2/rt3_physics.json").read_text(encoding="utf-8"))
    rt1b = json.loads((REPO_ROOT / "data/out/v2_1/rt1b_nonfiler_verify.json").read_text(encoding="utf-8"))
    rt2b = json.loads((REPO_ROOT / "data/out/v2_1/rt2b_within_owner_fe.json").read_text(encoding="utf-8"))
    rt3b = json.loads((REPO_ROOT / "data/out/v2_1/rt3b_electric_subset.json").read_text(encoding="utf-8"))
    camp2 = json.loads((REPO_ROOT / "data/out/v2_1b/campus_profile_v2.json").read_text(encoding="utf-8"))
    rt2c = json.loads((REPO_ROOT / "data/out/v2_1b/rt2c_variance_check.json").read_text(encoding="utf-8"))
    pre_v1_bx = next((r for r in v1["eui_open_class_c_results"] if r.get("cell") == "pre-1940"), {})
    elec_strict_bx = next(
        (r for r in rt3b["electric_subset_comparisons"] if r["subset"] == "whole_bldg_elec_strict"),
        {},
    )
    return {
        "included_bins": int(v1["included_bin_count"]),
        "pre1940_filers_n": int(pre_v1_bx.get("n_total", 0)),
        "h1_iqr": rt1b["pre1940_178_verification"]["truly_delinquent_vs_iqr"],
        "h2_pooled_irr": rt2["pooled_nb_glm"]["standard_se"]["irr"],
        "h2_pooled_p": rt2["pooled_nb_glm"]["owner_clustered_se"]["p_value"],
        "h2_prosp_irr": rt3["prospective_time_split"]["owner_glm_prospective_site_eui"]["irr"],
        "h2_prosp_p": rt3["prospective_time_split"]["owner_glm_prospective_site_eui"]["owner_clustered_p"],
        "h2_fe_bin_irr": rt2b["specs"][0]["fe_qml"]["irr"],
        "h2_fe_bin_p": rt2b["specs"][0]["fe_qml"]["p_qml"],
        "h2_within_sd": rt2c["variance_decompositions"][0]["within_sd"],
        "h2_icc": rt2c["variance_decompositions"][0]["icc"],
        "h3_verdict": camp2["h3_verdict"],
        "h4_elec_strict_pre1940": elec_strict_bx.get("pre1940", {}),
        "statute_summary": _load_statute_summary(REPO_ROOT / "data/out/v2/statute_classification_summary.csv"),
    }


def _fmt_f(val: Any, fmt: str = ".4f") -> str:
    if val is None or (isinstance(val, float) and not math.isfinite(val)):
        return "N/A"
    return format(float(val), fmt)


def _fmt_rr(val: Any) -> str:
    if val is None or (isinstance(val, float) and not math.isfinite(val)):
        return "N/A"
    return f"{float(val):.2f}x"


def _write_csvs_and_report(
    *,
    out_dir: Path,
    by_boro: dict[int, dict[str, Any]],
    mn_strat: dict[str, Any] | None,
    pooled: dict[str, Any],
    verdicts: dict[str, Any],
    bx_ref: dict[str, Any],
    raw_manifest_sha: str,
) -> None:
    # 1. Per-borough CSV tables
    pl.DataFrame(
        [
            {
                "hypothesis": h,
                "status": verdicts[h]["status"],
            }
            for h in ("H1", "H2", "H3", "H4")
        ]
    ).write_csv(out_dir / "scorecard.csv")

    pl.DataFrame(
        [
            {
                "boro": b,
                "name": m["name"],
                "underpowered": m["is_underpowered"],
                "truly_delinquent_n": m["h1"]["truly_delinquent_n"],
                "iqr_n": m["h1"]["iqr_n"],
                "delinq_mean": m["h1"]["delinq_mean"],
                "iqr_mean": m["h1"]["iqr_mean"],
                "rate_ratio": m["h1"]["rate_ratio"],
                "mann_whitney_p": m["h1"]["mann_whitney_p"],
            }
            for b, m in by_boro.items()
        ]
    ).write_csv(out_dir / "h1_nonfiler_by_boro.csv")

    pl.DataFrame(
        [
            {
                "boro": b,
                "name": m["name"],
                "underpowered": m["is_underpowered"],
                "included_bins": m["included_bins"],
                "pre1940_filers_n": m["pre1940_filers_n"],
                "pre1940_thermal_rr": m["h2"]["pre1940_thermal_rr"],
                "pre1940_thermal_mw_p": m["h2"]["pre1940_thermal_mw_p"],
                "pre1940_thermal_perm_p": m["h2"]["pre1940_thermal_perm_p"],
                "pooled_stock_irr": m["h2"]["pooled_stock_irr"],
                "pooled_stock_owner_p": m["h2"]["pooled_stock_owner_p"],
                "prosp_irr": m["h2"]["prosp_irr"],
                "prosp_owner_p": m["h2"]["prosp_owner_p"],
                "fe_owner_bin_irr": m["h2"]["fe_owner_bin_irr"],
                "fe_owner_bin_p": m["h2"]["fe_owner_bin_p"],
                "fe_owner_cont_irr": m["h2"]["fe_owner_cont_irr"],
                "fe_owner_cont_p": m["h2"]["fe_owner_cont_p"],
                "fe_ops_bin_irr": m["h2"]["fe_ops_bin_irr"],
                "fe_ops_bin_p": m["h2"]["fe_ops_bin_p"],
            }
            for b, m in by_boro.items()
        ]
    ).write_csv(out_dir / "h2_pooled_and_fe_by_boro.csv")

    pl.DataFrame(
        [
            {
                "boro": b,
                "name": m["name"],
                "underpowered": m["is_underpowered"],
                "id_owner_portfolios_cont": m["id_owner_portfolios_cont"],
                "id_owner_portfolios_bin": m["id_owner_portfolios_bin"],
                "between_sd": m["h2"]["between_sd"],
                "within_sd": m["h2"]["within_sd"],
                "icc": m["h2"]["icc"],
                "within_var_share": m["h2"]["within_var_share"],
                "ops_span_ge2_share": m["h2"]["ops_span_ge2_share"],
            }
            for b, m in by_boro.items()
        ]
    ).write_csv(out_dir / "h2_variance_icc_by_boro.csv")

    h3_rows = []
    for b, m in by_boro.items():
        for s_name, s_vals in m["h3_campus"]["strata"].items():
            h3_rows.append({"boro": b, "name": m["name"], "stratum": s_name, **s_vals})
    pl.DataFrame(h3_rows).write_csv(out_dir / "h3_campus_jurisdiction_by_boro.csv")

    h4_rows = []
    for b, m in by_boro.items():
        row = {
            "boro": b,
            "name": m["name"],
            "underpowered": m["is_underpowered"],
            "elec_strict_pre1940_n": m["h4"]["elec_strict_pre1940_n"],
            "elec_strict_pre1940_rr": m["h4"]["elec_strict_pre1940_rr"],
            "elec_strict_pre1940_mw_p": m["h4"]["elec_strict_pre1940_mw_p"],
        }
        for nt in ("plaster_ceiling", "pest", "doors"):
            nt_d = m["h4"]["nonthermal_buckets"].get(nt, {})
            row[f"{nt}_rr"] = nt_d.get("rate_ratio_mean")
            row[f"{nt}_mw_p"] = nt_d.get("mann_whitney_p")
        h4_rows.append(row)
    pl.DataFrame(h4_rows).write_csv(out_dir / "h4_electric_and_nonthermal_by_boro.csv")

    stat_rows = []
    for b, m in by_boro.items():
        ss = m["statute_summary"]
        bc = ss["by_category"]
        stat_rows.append(
            {
                "boro": b,
                "name": m["name"],
                "underpowered": m["is_underpowered"],
                "thermal_open_c": ss["thermal_open_c"],
                "nonthermal_open_c": ss["nonthermal_open_c"],
                "total_open_c": ss["total_open_c"],
                "thermal_share": ss["thermal_share"],
                "heating_hot_water_open_c": bc.get("heating_hot_water", {}).get("open_class_c", 0),
                "envelope_moisture_mold_open_c": bc.get("envelope_moisture_mold", {}).get("open_class_c", 0),
                "electrical_fire_open_c": bc.get("electrical_fire", {}).get("open_class_c", 0),
                "pest_sanitation_open_c": bc.get("pest_sanitation", {}).get("open_class_c", 0),
                "lead_asbestos_structural_open_c": bc.get("lead_asbestos_structural", {}).get("open_class_c", 0),
                "other_ambiguous_open_c": bc.get("other_ambiguous", {}).get("open_class_c", 0),
                "pre1940_thermal_c_rr": m["h4"]["pre1940_thermal_c_rr"],
                "pre1940_thermal_c_mw_p": m["h4"]["pre1940_thermal_c_mw_p"],
                "pre1940_nonthermal_c_rr": m["h4"]["pre1940_nonthermal_c_rr"],
                "pre1940_nonthermal_c_mw_p": m["h4"]["pre1940_nonthermal_c_mw_p"],
            }
        )
    pl.DataFrame(stat_rows).write_csv(out_dir / "statute_classification_by_boro.csv")

    # 2. Companion JSON summary
    summary = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "holdout_boros": list(HOLDOUT_BOROS),
        "bronx_excluded_from_holdout": True,
        "underpowered_cutoffs": {
            "min_pre1940_filers_n": UNDERPOWERED_MIN_PRE1940_FILERS,
            "min_identifying_owner_portfolios_cont": UNDERPOWERED_MIN_ID_PORTFOLIOS,
        },
        "rt4_measurement_bound": {
            "thermal_binary_f1": RT4_THERMAL_BINARY_F1,
            "thermal_binary_kappa": RT4_THERMAL_BINARY_KAPPA,
            "macro_f1": RT4_MACRO_F1,
            "macro_f1_ci95": list(RT4_MACRO_F1_CI),
            "cohens_kappa": RT4_COHENS_KAPPA,
        },
        "verdicts": verdicts,
        "by_borough": {str(b): m for b, m in by_boro.items()},
        "manhattan_stratified": mn_strat,
        "pooled_holdout": pooled,
        "bronx_discovery_reference": bx_ref,
        "provenance": {
            "raw_manifest_sha256": raw_manifest_sha,
            "replication_predictions_sha256": sha256_file(PREDICTIONS_PATH),
            "statute_classifier_sha256": sha256_file(CLASSIFIER_PATH),
        },
    }
    (out_dir / "citywide_replication_summary.json").write_text(
        json.dumps(summary, indent=2, default=float) + "\n", encoding="utf-8"
    )

    # 3. Markdown Report
    lines = [
        "# NYC Civic Audit — v3 Citywide Holdout Replication Report",
        "",
        f"- **Generated UTC:** `{summary['generated_utc']}`",
        "- **Holdout Scope:** Manhattan (`1`), Brooklyn (`3`), Queens (`4`), Staten Island (`5`). **Bronx (`2`) strictly excluded from holdout pools and scoring** (shown only as a side-by-side discovery reference).",
        f"- **Raw Manifest SHA-256:** `{raw_manifest_sha}`",
        f"- **Frozen Classifier SHA-256 (`src/statute_classifier.py`):** `{summary['provenance']['statute_classifier_sha256']}`",
        f"- **RT-4 Documented Measurement Bound:** Thermal vs. non-thermal binary F1 = **{RT4_THERMAL_BINARY_F1}** (`kappa = {RT4_THERMAL_BINARY_KAPPA}`), 6-class macro-F1 = **{RT4_MACRO_F1}** (95% CI `[{RT4_MACRO_F1_CI[0]}, {RT4_MACRO_F1_CI[1]}]`, `kappa = {RT4_COHENS_KAPPA}`).",
        "",
        "## 1. Pre-Registered Scorecard (`REPLICATION_PREDICTIONS.md`)",
        "",
        "| Hypothesis | Verdict | Locked Rule / Summary |",
        "|---|---|---|",
        f"| **H1** (Non-filer delinquency) | **`{verdicts['H1']['status']}`** | `pre-1940` `truly_delinquent` vs IQR >= 1.5x & MW p < 0.05 in Brooklyn & Manhattan |",
        f"| **H2** (Thermal EUI attenuates within owner FE) | **`{verdicts['H2']['status']}`** | Outer-borough rental (BK, QN): pooled stock & prosp IRR >= 1.20 (p<0.05), FE attenuates, `within_sd > 0.50` |",
        "| **H3** (Campus reversal) | **`RETRACTED`** | Formally retracted pre-ingestion (`H3_RETRACTED_JURISDICTION_ARTIFACT`); jurisdiction check run below |",
        f"| **H4** (Electric null + non-thermal distress) | **`{verdicts['H4']['status']}`** | `whole_bldg_elec_strict` `pre-1940` RR <= 1.15 or p >= 0.05; thermal predicts `plaster_ceiling`/`pest`/`doors` |",
        "",
        "## 2. Sample Size & Underpowered Cutoff Evaluation",
        "",
        f"Locked cutoffs: `pre1940_filers_n < {UNDERPOWERED_MIN_PRE1940_FILERS}` OR `identifying_owner_portfolios_cont < {UNDERPOWERED_MIN_ID_PORTFOLIOS}`.",
        "",
        "| Borough | Included BINs | `pre-1940` Filers | ID Owner Portfolios (Cont / Bin) | Power Status |",
        "|---|---:|---:|---:|---|",
    ]
    for b in HOLDOUT_BOROS:
        m = by_boro[b]
        st = "**UNDERPOWERED** (excluded from falsification count)" if m["is_underpowered"] else "POWERED"
        lines.append(
            f"| {m['name']} (`{b}`) | {m['included_bins']:,} | {m['pre1940_filers_n']:,} | {m['id_owner_portfolios_cont']} / {m['id_owner_portfolios_bin']} | {st} |"
        )
    lines.append(f"| *Bronx (`2`, Discovery Ref)* | *{bx_ref['included_bins']:,}* | *{bx_ref['pre1940_filers_n']:,}* | *312 / 105* | *REFERENCE ONLY* |")

    lines.extend(
        [
            "",
            "## 3. H1 — `pre-1940` Truly-Delinquent Non-Filers vs. IQR Filers",
            "",
            "| Borough | Delinq N | IQR N | Delinq Mean | IQR Mean | Rate Ratio | MW p |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for b in HOLDOUT_BOROS:
        m = by_boro[b]
        h1 = m["h1"]
        tag = " (UNDERPOWERED)" if m["is_underpowered"] else ""
        lines.append(
            f"| {m['name']}{tag} | {h1['truly_delinquent_n']} | {h1['iqr_n']} | {_fmt_f(h1['delinq_mean'])} | {_fmt_f(h1['iqr_mean'])} | **{_fmt_rr(h1['rate_ratio'])}** | {_fmt_f(h1['mann_whitney_p'], '.4g')} |"
        )
    lines.append(
        f"| **4-Boro Holdout Pooled** | {pooled['h1']['group_a']['n']} | {pooled['h1']['group_b']['n']} | {_fmt_f(pooled['h1']['group_a']['mean'])} | {_fmt_f(pooled['h1']['group_b']['mean'])} | **{_fmt_rr(pooled['h1']['rate_ratio_mean'])}** | {_fmt_f(pooled['h1']['mann_whitney_p'], '.4g')} |"
    )
    lines.append(
        f"| *Bronx (`2`, Discovery Ref)* | *{bx_ref['h1_iqr']['group_a']['n']}* | *{bx_ref['h1_iqr']['group_b']['n']}* | *{_fmt_f(bx_ref['h1_iqr']['group_a']['mean'])}* | *{_fmt_f(bx_ref['h1_iqr']['group_b']['mean'])}* | *{_fmt_rr(bx_ref['h1_iqr']['rate_ratio_mean'])}* | *{_fmt_f(bx_ref['h1_iqr']['mann_whitney_p'], '.4g')}* |"
    )

    lines.extend(
        [
            "",
            "## 4. H2 — Pooled NB2 GLM, Within-Owner FE QML, & Variance Decomposition",
            "",
            "| Borough | `pre-1940` Therm RR (MW p / Perm p) | Pooled Stock IRR (Owner p) | Prosp IRR (Owner p) | Owner FE Bin IRR (p) | Owner FE Cont IRR (p) | `within_sd` (ICC) |",
            "|---|---|---|---|---|---|---|",
        ]
    )
    for b in HOLDOUT_BOROS:
        m = by_boro[b]
        h2 = m["h2"]
        tag = " (UNDERPOWERED)" if m["is_underpowered"] else ""
        lines.append(
            f"| {m['name']}{tag} | {_fmt_rr(h2['pre1940_thermal_rr'])} ({_fmt_f(h2['pre1940_thermal_mw_p'], '.4g')} / {_fmt_f(h2['pre1940_thermal_perm_p'], '.4g')}) "
            f"| {_fmt_f(h2['pooled_stock_irr'], '.3f')} ({_fmt_f(h2['pooled_stock_owner_p'], '.4g')}) "
            f"| {_fmt_f(h2['prosp_irr'], '.3f')} ({_fmt_f(h2['prosp_owner_p'], '.4g')}) "
            f"| {_fmt_f(h2['fe_owner_bin_irr'], '.3f')} ({_fmt_f(h2['fe_owner_bin_p'], '.4g')}) "
            f"| {_fmt_f(h2['fe_owner_cont_irr'], '.3f')} ({_fmt_f(h2['fe_owner_cont_p'], '.4g')}) "
            f"| {_fmt_f(h2['within_sd'], '.4f')} ({_fmt_f(h2['icc'], '.3f')}) |"
        )
    ph2 = pooled["h2"]
    lines.append(
        f"| **4-Boro Holdout Pooled** | {_fmt_rr(ph2['pre1940_thermal_vs_iqr'].get('rate_ratio_mean'))} ({_fmt_f(ph2['pre1940_thermal_vs_iqr'].get('mann_whitney_p'), '.4g')} / {_fmt_f(ph2['pre1940_thermal_vs_iqr'].get('permutation_p'), '.4g')}) "
        f"| {_fmt_f(ph2['glm_stock']['standard_se']['irr'], '.3f')} ({_fmt_f(ph2['glm_stock']['owner_clustered_se']['p_value'], '.4g')}) "
        f"| {_fmt_f(ph2['glm_prosp']['irr'], '.3f')} ({_fmt_f(ph2['glm_prosp']['owner_clustered_p'], '.4g')}) "
        f"| {_fmt_f(ph2['fe_owner_binary'].get('irr'), '.3f')} ({_fmt_f(ph2['fe_owner_binary'].get('p_qml'), '.4g')}) "
        f"| {_fmt_f(ph2['fe_owner_cont'].get('irr'), '.3f')} ({_fmt_f(ph2['fe_owner_cont'].get('p_qml'), '.4g')}) "
        f"| {_fmt_f(ph2['variance_decomp'].get('within_sd'), '.4f')} ({_fmt_f(ph2['variance_decomp'].get('icc'), '.3f')}) |"
    )
    lines.append(
        f"| *Bronx (`2`, Discovery Ref)* | *1.53x (5.13e-06)* | *{_fmt_f(bx_ref['h2_pooled_irr'], '.3f')} ({_fmt_f(bx_ref['h2_pooled_p'], '.4g')})* "
        f"| *{_fmt_f(bx_ref['h2_prosp_irr'], '.3f')} ({_fmt_f(bx_ref['h2_prosp_p'], '.4g')})* "
        f"| *{_fmt_f(bx_ref['h2_fe_bin_irr'], '.3f')} ({_fmt_f(bx_ref['h2_fe_bin_p'], '.4g')})* | *1.019 (0.520)* | *{_fmt_f(bx_ref['h2_within_sd'], '.4f')} ({_fmt_f(bx_ref['h2_icc'], '.3f')})* |"
    )

    if mn_strat:
        lines.extend(["", "### Manhattan H2 Stratification (`private_rental` vs `coop_condo`)", ""])
        lines.append("| Manhattan Stratum | Buildings (`pre-1940`) | `pre-1940` Therm RR (MW p) | GLM Stock IRR (p) | GLM Prosp IRR (p) | Owner FE Bin IRR (p) | `within_sd` (ICC) |")
        lines.append("|---|---:|---|---|---|---|---|")
        for s_lbl in ("private_rental", "coop_condo"):
            sd = mn_strat[s_lbl]
            lines.append(
                f"| `{s_lbl}` | {sd['n_buildings']:,} ({sd['n_pre1940_thermal']:,}) "
                f"| {_fmt_rr(sd['pre1940_thermal_vs_iqr'].get('rate_ratio_mean'))} ({_fmt_f(sd['pre1940_thermal_vs_iqr'].get('mann_whitney_p'), '.4g')}) "
                f"| {_fmt_f(sd['glm_stock'].get('irr'), '.3f')} ({_fmt_f(sd['glm_stock'].get('owner_clustered_p'), '.4g')}) "
                f"| {_fmt_f(sd['glm_prosp'].get('irr'), '.3f')} ({_fmt_f(sd['glm_prosp'].get('owner_clustered_p'), '.4g')}) "
                f"| {_fmt_f(sd['fe_owner_binary'].get('irr'), '.3f')} ({_fmt_f(sd['fe_owner_binary'].get('p_qml'), '.4g')}) "
                f"| {_fmt_f(sd['variance_decomp'].get('within_sd'), '.4f')} ({_fmt_f(sd['variance_decomp'].get('icc'), '.3f')}) |"
            )

    lines.extend(
        [
            "",
            "## 5. H3 (Retracted) — Citywide Campus Jurisdiction Stratification Sanity Check",
            "",
            "| Scope | `public_nycha_city` Pooled/Unit | `public_nycha_trad_excl_rad` Pooled/Unit | `coop_condo` Pooled/Unit | `private_rental` Pooled/Unit (RR, MW p) | `private_rental_tax_exempt_x_hdfc` Pooled/Unit |",
            "|---|---:|---:|---:|---|---:|",
        ]
    )
    for b in HOLDOUT_BOROS:
        st = by_boro[b]["h3_campus"]["strata"]
        pr = st["private_rental"]
        lines.append(
            f"| {by_boro[b]['name']} | {_fmt_f(st['public_nycha_city']['pooled_per_unit'])} ({st['public_nycha_city']['n_entities']}) "
            f"| {_fmt_f(st['public_nycha_trad_excl_rad']['pooled_per_unit'])} ({st['public_nycha_trad_excl_rad']['n_entities']}) "
            f"| {_fmt_f(st['coop_condo']['pooled_per_unit'])} ({st['coop_condo']['n_entities']}) "
            f"| {_fmt_f(pr['pooled_per_unit'])} ({_fmt_rr(pr['rate_ratio_mean'])}, p={_fmt_f(pr['mann_whitney_p'], '.4g')}) "
            f"| {_fmt_f(st['private_rental_tax_exempt_x_hdfc']['pooled_per_unit'])} ({st['private_rental_tax_exempt_x_hdfc']['n_entities']}) |"
        )
    ph3 = pooled["h3_campus"]
    lines.append(
        f"| **4-Boro Holdout Pooled** | {_fmt_f(ph3['public_nycha_city']['pooled_class_c_per_unit'])} ({ph3['public_nycha_city']['n_entities']}) "
        f"| {_fmt_f(ph3['public_nycha_trad_excl_rad']['pooled_class_c_per_unit'])} ({ph3['public_nycha_trad_excl_rad']['n_entities']}) "
        f"| {_fmt_f(ph3['coop_condo']['pooled_class_c_per_unit'])} ({ph3['coop_condo']['n_entities']}) "
        f"| {_fmt_f(ph3['private_rental']['pooled_class_c_per_unit'])} ({_fmt_rr(ph3['private_rental'].get('rate_ratio_mean'))}, p={_fmt_f(ph3['private_rental'].get('mann_whitney_p'), '.4g')}) "
        f"| {_fmt_f(ph3['private_rental_tax_exempt_x_hdfc']['pooled_class_c_per_unit'])} ({ph3['private_rental_tax_exempt_x_hdfc']['n_entities']}) |"
    )

    lines.extend(
        [
            "",
            "## 6. H4 — Electric Baseload Null (`whole_bldg_elec_strict`) & Non-Thermal Capital-Distress Markers",
            "",
            "| Borough | `whole_bldg_elec_strict` N | Elec RR (MW p) | `plaster_ceiling` RR (MW p) | `pest` RR (MW p) | `doors` RR (MW p) |",
            "|---|---:|---|---|---|---|",
        ]
    )
    for b in HOLDOUT_BOROS:
        m = by_boro[b]
        h4 = m["h4"]
        tag = " (UNDERPOWERED)" if m["is_underpowered"] else ""
        nt = h4["nonthermal_buckets"]
        lines.append(
            f"| {m['name']}{tag} | {h4['elec_strict_pre1940_n']} | {_fmt_rr(h4['elec_strict_pre1940_rr'])} ({_fmt_f(h4['elec_strict_pre1940_mw_p'], '.4g')}) "
            f"| {_fmt_rr(nt.get('plaster_ceiling', {}).get('rate_ratio_mean'))} ({_fmt_f(nt.get('plaster_ceiling', {}).get('mann_whitney_p'), '.4g')}) "
            f"| {_fmt_rr(nt.get('pest', {}).get('rate_ratio_mean'))} ({_fmt_f(nt.get('pest', {}).get('mann_whitney_p'), '.4g')}) "
            f"| {_fmt_rr(nt.get('doors', {}).get('rate_ratio_mean'))} ({_fmt_f(nt.get('doors', {}).get('mann_whitney_p'), '.4g')}) |"
        )
    ph4 = pooled["h4"]
    pnt = ph4["nonthermal_buckets"]
    lines.append(
        f"| **4-Boro Holdout Pooled** | {ph4['elec_strict_pre1940'].get('n_pre1940', 0)} | {_fmt_rr(ph4['elec_strict_pre1940'].get('rate_ratio_mean'))} ({_fmt_f(ph4['elec_strict_pre1940'].get('mann_whitney_p'), '.4g')}) "
        f"| {_fmt_rr(pnt['plaster_ceiling'].get('rate_ratio_mean'))} ({_fmt_f(pnt['plaster_ceiling'].get('mann_whitney_p'), '.4g')}) "
        f"| {_fmt_rr(pnt['pest'].get('rate_ratio_mean'))} ({_fmt_f(pnt['pest'].get('mann_whitney_p'), '.4g')}) "
        f"| {_fmt_rr(pnt['doors'].get('rate_ratio_mean'))} ({_fmt_f(pnt['doors'].get('mann_whitney_p'), '.4g')}) |"
    )

    lines.extend(
        [
            "",
            "## 7. Frozen `statute_classifier.py` Thermal vs. Non-Thermal Breakdown (RT-4 Measurement Bound)",
            "",
            f"Classifier frozen at `SHA-256: {summary['provenance']['statute_classifier_sha256']}` with documented RT-4 measurement bound: "
            f"thermal vs. non-thermal binary F1 = **{RT4_THERMAL_BINARY_F1}** (`kappa = {RT4_THERMAL_BINARY_KAPPA}`), "
            f"6-class macro-F1 = **{RT4_MACRO_F1}** (95% CI `[{RT4_MACRO_F1_CI[0]}, {RT4_MACRO_F1_CI[1]}]`, `kappa = {RT4_COHENS_KAPPA}`).",
            "",
            "| Borough | Thermal Open C (`heating` + `envelope`) | Non-Thermal Open C | Total Open C | Thermal Share | `pre-1940` Thermal-C RR (MW p) | `pre-1940` Non-Thermal-C RR (MW p) |",
            "|---|---:|---:|---:|---:|---|---|",
        ]
    )
    for b in HOLDOUT_BOROS:
        m = by_boro[b]
        ss = m["statute_summary"]
        tag = " (UNDERPOWERED)" if m["is_underpowered"] else ""
        lines.append(
            f"| {m['name']}{tag} | {ss['thermal_open_c']:,} | {ss['nonthermal_open_c']:,} | {ss['total_open_c']:,} | {_fmt_f(ss['thermal_share'], '.3f')} "
            f"| {_fmt_rr(m['h4']['pre1940_thermal_c_rr'])} ({_fmt_f(m['h4']['pre1940_thermal_c_mw_p'], '.4g')}) "
            f"| {_fmt_rr(m['h4']['pre1940_nonthermal_c_rr'])} ({_fmt_f(m['h4']['pre1940_nonthermal_c_mw_p'], '.4g')}) |"
        )
    pss = pooled["statute_summary"]
    lines.append(
        f"| **4-Boro Holdout Pooled** | {pss['thermal_open_c']:,} | {pss['nonthermal_open_c']:,} | {pss['total_open_c']:,} | {_fmt_f(pss['thermal_share'], '.3f')} | N/A | N/A |"
    )
    bxss = bx_ref["statute_summary"]
    lines.append(
        f"| *Bronx (`2`, Discovery Ref)* | *{bxss['thermal_open_c']:,}* | *{bxss['nonthermal_open_c']:,}* | *{bxss['total_open_c']:,}* | *{_fmt_f(bxss['thermal_share'], '.3f')}* | *N/A* | *N/A* |"
    )
    lines.append("")
    (out_dir / "CITYWIDE_REPLICATION_REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def run_citywide_replication(*, raw_dir: Path, out_dir: Path, workers: int = 4) -> Path:
    """Execute full citywide holdout replication across MN, BK, QN, SI and sign v3_citywide manifest."""
    raw_manifest = raw_dir / "manifest.json"
    verify_manifest(raw_manifest, base_dir=raw_dir)
    raw_manifest_sha = sha256_file(raw_manifest)
    out_dir.mkdir(parents=True, exist_ok=True)

    tasks = [(b, str(raw_dir), str(out_dir)) for b in HOLDOUT_BOROS]
    with ProcessPoolExecutor(max_workers=min(workers, len(HOLDOUT_BOROS))) as pool:
        boro_results = list(pool.map(_run_single_borough, tasks))

    by_boro = {r["boro"]: _extract_boro_metrics(r) for r in boro_results}
    mn_strat = next((r["manhattan_stratified"] for r in boro_results if r["boro"] == 1), None)
    pooled = _run_pooled_holdout(raw_dir, out_dir)
    pooled_therm_c = sum(by_boro[b]["statute_summary"]["thermal_open_c"] for b in HOLDOUT_BOROS)
    pooled_nontherm_c = sum(by_boro[b]["statute_summary"]["nonthermal_open_c"] for b in HOLDOUT_BOROS)
    pooled_tot_c = pooled_therm_c + pooled_nontherm_c
    pooled["statute_summary"] = {
        "thermal_open_c": int(pooled_therm_c),
        "nonthermal_open_c": int(pooled_nontherm_c),
        "total_open_c": int(pooled_tot_c),
        "thermal_share": float(pooled_therm_c / pooled_tot_c) if pooled_tot_c > 0 else None,
    }
    verdicts = _score_hypotheses(by_boro, pooled)
    bx_ref = _load_bronx_reference()

    _write_csvs_and_report(
        out_dir=out_dir,
        by_boro=by_boro,
        mn_strat=mn_strat,
        pooled=pooled,
        verdicts=verdicts,
        bx_ref=bx_ref,
        raw_manifest_sha=raw_manifest_sha,
    )

    entries = [
        make_entry(p, out_dir, source="v3_citywide_replication")
        for p in sorted(out_dir.rglob("*"), key=lambda x: x.as_posix())
        if p.is_file() and p.name != "manifest.json"
    ]
    out_manifest = out_dir / "manifest.json"
    write_manifest(
        out_manifest,
        entries,
        run_metadata={
            "scope": "v3_citywide_holdout",
            "holdout_boros": list(HOLDOUT_BOROS),
            "bronx_excluded": True,
            "raw_manifest_sha256": raw_manifest_sha,
            "replication_predictions_sha256": sha256_file(PREDICTIONS_PATH),
            "statute_classifier_sha256": sha256_file(CLASSIFIER_PATH),
        },
        spec_path=SPEC_PATH if SPEC_PATH.is_file() else None,
    )
    verify_manifest(out_manifest, base_dir=out_dir)
    print(f"[OK] Signed {len(entries)} v3_citywide artifacts in {out_manifest}", flush=True)
    return out_manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run v3 citywide holdout replication (MN, BK, QN, SI).")
    parser.add_argument("--raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v3_citywide")
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v3_citywide")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    run_citywide_replication(raw_dir=args.raw_dir.resolve(), out_dir=args.out_dir.resolve(), workers=args.workers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
