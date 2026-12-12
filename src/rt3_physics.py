"""RT-3 Physics Falsification: GFA Discrepancy, Thermal vs Electric Split, Oil Sawtooth, Prospective Incidence."""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import polars as pl
import statsmodels.api as sm
from scipy.stats import mannwhitneyu

from src.boro import add_boro_argument, get_borough
from src.build_audit import N_PERMUTATIONS, RNG_SEED, _permutation_pvalue_two_sided
from src.receipts import verify_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _compare_top_vs_iqr(
    df: pl.DataFrame,
    exposure_col: str,
    outcome_col: str,
    label: str,
) -> dict[str, Any]:
    sub = df.filter(pl.col(exposure_col).is_not_null() & pl.col(outcome_col).is_not_null())
    if sub.height < 10:
        return {"label": label, "insufficient_n": True, "n": int(sub.height)}
    p25, p75, p90 = np.percentile(sub[exposure_col].to_numpy(), [25, 75, 90])
    top = sub.filter(pl.col(exposure_col) >= float(p90))
    iqr = sub.filter((pl.col(exposure_col) >= float(p25)) & (pl.col(exposure_col) <= float(p75)))
    if top.height < 2 or iqr.height < 2:
        return {"label": label, "insufficient_n": True, "n": int(sub.height)}
    x = top[outcome_col].to_numpy()
    y = iqr[outcome_col].to_numpy()
    mw = mannwhitneyu(x, y, alternative="two-sided")
    perm_p = _permutation_pvalue_two_sided(x, y, n_perm=N_PERMUTATIONS, seed=RNG_SEED)
    top_mean = float(np.mean(x))
    iqr_mean = float(np.mean(y))
    return {
        "label": label,
        "insufficient_n": False,
        "n_top": int(top.height),
        "n_iqr": int(iqr.height),
        "top_median": float(np.median(x)),
        "iqr_median": float(np.median(y)),
        "top_mean": top_mean,
        "iqr_mean": iqr_mean,
        "rate_ratio_mean": float(top_mean / iqr_mean) if iqr_mean > 0 else None,
        "mann_whitney_p": float(mw.pvalue),
        "permutation_p": float(perm_p),
    }


def _quick_owner_clustered_glm(
    df_pd: pd.DataFrame,
    outcome_count_col: str,
    exposure_col: str,
    include_era: bool = True,
) -> dict[str, Any]:
    sub = df_pd.dropna(subset=[outcome_count_col, exposure_col, "pluto_unitsres", "owner_cluster_id"]).copy()
    p90 = float(np.percentile(sub[exposure_col].to_numpy(dtype=float), 90))
    sub["top_decile_exp"] = (sub[exposure_col] >= p90).astype(float)
    y = sub[outcome_count_col].to_numpy(dtype=float)
    offset = np.log(sub["pluto_unitsres"].to_numpy(dtype=float))

    cat_cols = ["nta", "unit_band", "cbl_pathway"]
    if include_era:
        cat_cols = ["era"] + cat_cols
    dummies = pd.get_dummies(sub[cat_cols], drop_first=True, dtype=float)
    X_df = pd.concat(
        [pd.Series(1.0, index=sub.index, name="const"), sub["top_decile_exp"], dummies],
        axis=1,
    )
    keep = ["const"] + [c for c in X_df.columns if c != "const" and X_df[c].std() > 0]
    X_df = X_df[keep]
    X = X_df.to_numpy(dtype=float)
    top_idx = keep.index("top_decile_exp")

    pois = sm.GLM(y, X, family=sm.families.Poisson(), offset=offset).fit(maxiter=100)
    mu = np.clip(pois.mu, 1e-6, None)
    alpha_raw = float(np.sum((((y - mu) ** 2 - y) / mu) * mu) / np.sum(mu * mu))
    alpha_hat = max(0.05, min(alpha_raw, 20.0))
    nb_fit = sm.GLM(y, X, family=sm.families.NegativeBinomial(alpha=alpha_hat), offset=offset).fit(
        cov_type="cluster", cov_kwds={"groups": sub["owner_cluster_id"].to_numpy()}, maxiter=100
    )
    beta = float(nb_fit.params[top_idx])
    se = float(nb_fit.bse[top_idx])
    return {
        "n_buildings": int(len(sub)),
        "nb2_alpha_hat": alpha_hat,
        "irr": float(np.exp(beta)),
        "ci95_low": float(np.exp(beta - 1.96 * se)),
        "ci95_high": float(np.exp(beta + 1.96 * se)),
        "owner_clustered_p": float(nb_fit.pvalues[top_idx]),
    }


def run_rt3_physics(
    *,
    v1_raw_dir: Path,
    v1_out_dir: Path,
    v2_raw_dir: Path,
    v2_out_dir: Path,
    boro: int = 2,
) -> dict[str, Any]:
    """Execute RT-3 physics falsification tests."""
    boro_spec = get_borough(boro)
    verify_manifest(v1_raw_dir / "manifest.json", base_dir=v1_raw_dir)
    verify_manifest(v1_out_dir / "manifest.json", base_dir=v1_out_dir)
    verify_manifest(v2_raw_dir / "manifest.json", base_dir=v2_raw_dir)
    v2_out_dir.mkdir(parents=True, exist_ok=True)

    audit_path = (v1_out_dir / boro_spec.audit_filename).resolve().as_posix()
    ll84_path = (v1_raw_dir / boro_spec.ll84_filename).resolve().as_posix()
    hpd_path = (v1_raw_dir / boro_spec.hpd_filename).resolve().as_posix()
    statute_path = (v2_out_dir / "bin_statute_counts.parquet").resolve().as_posix()
    clusters_path = (v2_out_dir / "bin_clusters.parquet").resolve().as_posix()

    con = duckdb.connect(":memory:")
    try:
        df = con.execute(
            f"""
            WITH ll84_fuels AS (
                SELECT
                    TRY_CAST(report_year AS INTEGER) AS yr,
                    TRIM(property_id) AS property_id,
                    TRIM(COALESCE(metered_areas_energy, '')) AS metered_areas_energy,
                    TRY_CAST(NULLIF(NULLIF(TRIM(property_gfa_self_reported), ''), 'Not Available') AS DOUBLE) AS ll84_gfa,
                    TRY_CAST(NULLIF(NULLIF(TRIM(site_eui_kbtu_ft), ''), 'Not Available') AS DOUBLE) AS site_eui,
                    TRY_CAST(NULLIF(NULLIF(TRIM(electricity_use_grid_purchase), ''), 'Not Available') AS DOUBLE) AS elec_kbtu,
                    TRY_CAST(NULLIF(NULLIF(TRIM(natural_gas_use_kbtu), ''), 'Not Available') AS DOUBLE) AS gas_kbtu,
                    TRY_CAST(NULLIF(NULLIF(TRIM(fuel_oil_1_use_kbtu), ''), 'Not Available') AS DOUBLE) AS oil1_kbtu,
                    TRY_CAST(NULLIF(NULLIF(TRIM(fuel_oil_2_use_kbtu), ''), 'Not Available') AS DOUBLE) AS oil2_kbtu,
                    TRY_CAST(NULLIF(NULLIF(TRIM(fuel_oil_4_use_kbtu), ''), 'Not Available') AS DOUBLE) AS oil4_kbtu,
                    TRY_CAST(NULLIF(NULLIF(TRIM(fuel_oil_5_6_use_kbtu), ''), 'Not Available') AS DOUBLE) AS oil56_kbtu,
                    TRY_CAST(NULLIF(NULLIF(TRIM(district_steam_use_kbtu), ''), 'Not Available') AS DOUBLE) AS steam_kbtu
                FROM read_parquet('{ll84_path}')
                WHERE TRY_CAST(report_year AS INTEGER) IN (2024, 2025)
                QUALIFY ROW_NUMBER() OVER (PARTITION BY yr, TRIM(property_id) ORDER BY report_submission_date DESC NULLS LAST) = 1
            ),
            f24 AS (SELECT * FROM ll84_fuels WHERE yr = 2024),
            f25 AS (SELECT * FROM ll84_fuels WHERE yr = 2025),
            hpd_split AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                    SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C'
                                  AND TRY_CAST(inspectiondate AS DATE) >= DATE '2025-01-01'
                             THEN 1 ELSE 0 END) AS prospective_2025_2026_class_c,
                    SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C'
                                  AND TRY_CAST(inspectiondate AS DATE) >= DATE '2025-01-01'
                                  AND LOWER(TRIM(COALESCE(violationstatus, ''))) = 'open'
                             THEN 1 ELSE 0 END) AS prospective_2025_2026_open_class_c,
                    SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C'
                                  AND (TRY_CAST(inspectiondate AS DATE) < DATE '2025-01-01' OR TRY_CAST(inspectiondate AS DATE) IS NULL)
                                  AND LOWER(TRIM(COALESCE(violationstatus, ''))) = 'open'
                             THEN 1 ELSE 0 END) AS legacy_pre2025_open_class_c
                FROM read_parquet('{hpd_path}')
                GROUP BY 1
            )
            SELECT
                a.property_id,
                a.report_year,
                a.bin_7,
                a.bbl_10,
                a.era,
                a.pluto_unitsres,
                a.pluto_bldgarea,
                a.effective_gfa_sqft,
                a.site_eui_kbtu_ft,
                a.open_class_c,
                a.open_class_c_per_unit,
                cl.owner_cluster_id,
                cl.ops_cluster_id,
                cl.nta,
                cl.unit_band,
                cl.cbl_pathway,
                f24.metered_areas_energy,
                f24.ll84_gfa,
                CASE
                    WHEN a.pluto_bldgarea IS NOT NULL AND a.pluto_bldgarea > 0 AND f24.ll84_gfa IS NOT NULL
                    THEN ABS(f24.ll84_gfa - a.pluto_bldgarea) / a.pluto_bldgarea
                    ELSE NULL
                END AS gfa_rel_diff,
                (a.pluto_bldgarea IS NOT NULL AND a.pluto_bldgarea > 0 AND f24.ll84_gfa IS NOT NULL
                 AND ABS(f24.ll84_gfa - a.pluto_bldgarea) / a.pluto_bldgarea > 0.15) AS flag_gfa_discrepancy_gt15,
                (
                    COALESCE(f24.gas_kbtu, 0.0) + COALESCE(f24.oil1_kbtu, 0.0) + COALESCE(f24.oil2_kbtu, 0.0)
                    + COALESCE(f24.oil4_kbtu, 0.0) + COALESCE(f24.oil56_kbtu, 0.0) + COALESCE(f24.steam_kbtu, 0.0)
                ) / NULLIF(a.effective_gfa_sqft, 0) AS thermal_eui_2024,
                f24.elec_kbtu / NULLIF(a.effective_gfa_sqft, 0) AS electric_eui_2024,
                (COALESCE(f24.oil1_kbtu, 0.0) + COALESCE(f24.oil2_kbtu, 0.0) + COALESCE(f24.oil4_kbtu, 0.0) + COALESCE(f24.oil56_kbtu, 0.0) > 0
                 OR COALESCE(f25.oil1_kbtu, 0.0) + COALESCE(f25.oil2_kbtu, 0.0) + COALESCE(f25.oil4_kbtu, 0.0) + COALESCE(f25.oil56_kbtu, 0.0) > 0) AS is_oil_heated,
                (
                    COALESCE(f25.gas_kbtu, 0.0) + COALESCE(f25.oil1_kbtu, 0.0) + COALESCE(f25.oil2_kbtu, 0.0)
                    + COALESCE(f25.oil4_kbtu, 0.0) + COALESCE(f25.oil56_kbtu, 0.0) + COALESCE(f25.steam_kbtu, 0.0)
                ) / NULLIF(COALESCE(f25.ll84_gfa, a.effective_gfa_sqft), 0) AS thermal_eui_2025,
                f25.elec_kbtu / NULLIF(COALESCE(f25.ll84_gfa, a.effective_gfa_sqft), 0) AS electric_eui_2025,
                (f25.property_id IS NOT NULL AND f25.site_eui IS NOT NULL AND f25.site_eui > 0 AND f25.site_eui <= 1000) AS has_valid_2025,
                COALESCE(st.open_class_c_thermal, 0) AS open_class_c_thermal,
                COALESCE(st.open_class_c_nonthermal, 0) AS open_class_c_nonthermal,
                (COALESCE(st.open_class_c_thermal, 0)::DOUBLE / a.pluto_unitsres) AS open_class_c_thermal_per_unit,
                (COALESCE(st.open_class_c_nonthermal, 0)::DOUBLE / a.pluto_unitsres) AS open_class_c_nonthermal_per_unit,
                COALESCE(hs.prospective_2025_2026_class_c, 0) AS prospective_2025_2026_class_c,
                COALESCE(hs.prospective_2025_2026_open_class_c, 0) AS prospective_2025_2026_open_class_c,
                COALESCE(hs.legacy_pre2025_open_class_c, 0) AS legacy_pre2025_open_class_c,
                (COALESCE(hs.prospective_2025_2026_class_c, 0)::DOUBLE / a.pluto_unitsres) AS prospective_class_c_per_unit,
                (COALESCE(hs.legacy_pre2025_open_class_c, 0)::DOUBLE / a.pluto_unitsres) AS legacy_open_class_c_per_unit
            FROM read_parquet('{audit_path}') a
            LEFT JOIN f24 ON a.property_id = f24.property_id
            LEFT JOIN f25 ON a.property_id = f25.property_id
            LEFT JOIN read_parquet('{statute_path}') st ON a.bin_7 = st.bin_7
            LEFT JOIN read_parquet('{clusters_path}') cl ON a.bin_7 = cl.bin_7
            LEFT JOIN hpd_split hs ON a.bin_7 = hs.bin_7
            """
        ).pl()
    finally:
        con.close()

    # Compute YoY thermal/electric swings & oil delivery_timing_artifact + 2yr avg thermal EUI
    df = df.with_columns(
        pl.when(pl.col("has_valid_2025") & (pl.col("thermal_eui_2024") > 0))
        .then((pl.col("thermal_eui_2025") - pl.col("thermal_eui_2024")).abs() / pl.col("thermal_eui_2024"))
        .otherwise(None)
        .alias("yoy_thermal_swing"),
        pl.when(pl.col("has_valid_2025") & (pl.col("electric_eui_2024") > 0))
        .then((pl.col("electric_eui_2025") - pl.col("electric_eui_2024")).abs() / pl.col("electric_eui_2024"))
        .otherwise(None)
        .alias("yoy_electric_swing"),
        pl.when(pl.col("has_valid_2025") & pl.col("thermal_eui_2025").is_not_null())
        .then((pl.col("thermal_eui_2024") + pl.col("thermal_eui_2025")) / 2.0)
        .otherwise(pl.col("thermal_eui_2024"))
        .alias("thermal_eui_2yr_avg"),
    ).with_columns(
        (
            pl.col("is_oil_heated")
            & (pl.col("yoy_thermal_swing") > 0.40)
            & (pl.col("yoy_electric_swing").is_not_null())
            & (pl.col("yoy_electric_swing") < 0.15)
        )
        .fill_null(False)
        .alias("delivery_timing_artifact")
    )
    df.write_parquet(v2_out_dir / "rt3_building_physics.parquet", compression="zstd")

    # 1. GFA Discrepancy Audit
    df_clean_gfa = df.filter(~pl.col("flag_gfa_discrepancy_gt15"))
    gfa_era_with = [
        _compare_top_vs_iqr(df if e == "all_eras" else df.filter(pl.col("era") == e), "site_eui_kbtu_ft", "open_class_c_per_unit", f"with_gfa_flagged_{e}")
        for e in ("all_eras", "pre-1940", "1940-1979", "1980+")
    ]
    gfa_era_without = [
        _compare_top_vs_iqr(df_clean_gfa if e == "all_eras" else df_clean_gfa.filter(pl.col("era") == e), "site_eui_kbtu_ft", "open_class_c_per_unit", f"without_gfa_flagged_{e}")
        for e in ("all_eras", "pre-1940", "1940-1979", "1980+")
    ]
    df_pd = df.to_pandas()
    df_clean_gfa_pd = df_clean_gfa.to_pandas()
    gfa_glm_with = _quick_owner_clustered_glm(df_pd, "open_class_c", "site_eui_kbtu_ft", include_era=True)
    gfa_glm_without = _quick_owner_clustered_glm(df_clean_gfa_pd, "open_class_c", "site_eui_kbtu_ft", include_era=True)

    # 2. Thermal vs Electric Split
    metered_counts = df.group_by("metered_areas_energy").agg(pl.len().alias("n")).sort("n", descending=True).to_dicts()
    therm_vs_elec: dict[str, list[dict[str, Any]]] = {"thermal_eui": [], "electric_eui": []}
    for exp_col, key in (("thermal_eui_2024", "thermal_eui"), ("electric_eui_2024", "electric_eui")):
        for e in ("all_eras", "pre-1940", "1940-1979", "1980+"):
            sub = df if e == "all_eras" else df.filter(pl.col("era") == e)
            therm_vs_elec[key].append(
                {
                    "era": e,
                    "all_open_c": _compare_top_vs_iqr(sub, exp_col, "open_class_c_per_unit", f"{key}_all_c_{e}"),
                    "thermal_c": _compare_top_vs_iqr(sub, exp_col, "open_class_c_thermal_per_unit", f"{key}_thermal_c_{e}"),
                    "nonthermal_c": _compare_top_vs_iqr(sub, exp_col, "open_class_c_nonthermal_per_unit", f"{key}_nonthermal_c_{e}"),
                }
            )

    # 3. Oil Sawtooth Check
    oil_df = df.filter(pl.col("is_oil_heated"))
    oil_panel = oil_df.filter(pl.col("has_valid_2025"))
    oil_sawtooth_res = {
        "oil_heated_buildings_n": int(oil_df.height),
        "oil_heated_2yr_panel_n": int(oil_panel.height),
        "delivery_timing_artifact_n": int(oil_panel.filter(pl.col("delivery_timing_artifact")).height),
        "all_buildings_2yr_avg_thermal_pre1940": _compare_top_vs_iqr(
            df.filter(pl.col("era") == "pre-1940"), "thermal_eui_2yr_avg", "open_class_c_per_unit", "2yr_avg_thermal_pre1940"
        ),
        "all_buildings_2yr_avg_thermal_all": _compare_top_vs_iqr(
            df, "thermal_eui_2yr_avg", "open_class_c_per_unit", "2yr_avg_thermal_all"
        ),
    }

    # 4. Prospective Time Split (CY2025-2026 Incidence vs Legacy Open Stock)
    prosp_site_eui = [
        _compare_top_vs_iqr(df if e == "all_eras" else df.filter(pl.col("era") == e), "site_eui_kbtu_ft", "prospective_class_c_per_unit", f"prosp_site_eui_{e}")
        for e in ("all_eras", "pre-1940", "1940-1979", "1980+")
    ]
    prosp_thermal_eui = [
        _compare_top_vs_iqr(df if e == "all_eras" else df.filter(pl.col("era") == e), "thermal_eui_2024", "prospective_class_c_per_unit", f"prosp_thermal_eui_{e}")
        for e in ("all_eras", "pre-1940", "1940-1979", "1980+")
    ]
    prosp_glm_site = _quick_owner_clustered_glm(df_pd, "prospective_2025_2026_class_c", "site_eui_kbtu_ft", include_era=True)
    prosp_glm_thermal = _quick_owner_clustered_glm(df_pd, "prospective_2025_2026_class_c", "thermal_eui_2024", include_era=True)

    payload = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "gfa_discrepancy_audit": {
            "total_audit_buildings": int(df.height),
            "flagged_gt_15pct_n": int(df.filter(pl.col("flag_gfa_discrepancy_gt15")).height),
            "era_with_flagged": gfa_era_with,
            "era_without_flagged": gfa_era_without,
            "glm_with_flagged": gfa_glm_with,
            "glm_without_flagged": gfa_glm_without,
        },
        "thermal_vs_electric_split": {
            "metered_areas_breakdown": metered_counts,
            "comparisons": therm_vs_elec,
        },
        "oil_delivery_sawtooth": oil_sawtooth_res,
        "prospective_time_split": {
            "total_prospective_2025_2026_class_c": int(df["prospective_2025_2026_class_c"].sum()),
            "total_legacy_pre2025_open_class_c": int(df["legacy_pre2025_open_class_c"].sum()),
            "site_eui_comparisons": prosp_site_eui,
            "thermal_eui_comparisons": prosp_thermal_eui,
            "owner_glm_prospective_site_eui": prosp_glm_site,
            "owner_glm_prospective_thermal_eui": prosp_glm_thermal,
        },
    }
    (v2_out_dir / "rt3_physics.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    md = [
        "# RT-3 Physics Falsification Report",
        "",
        "## 1. GFA Discrepancy Audit (`|LL84_GFA - PLUTO.bldgarea| / PLUTO > 15%`)",
        "",
        f"- Flagged denominator-discrepancy buildings: **{payload['gfa_discrepancy_audit']['flagged_gt_15pct_n']} / {df.height:,}**",
        f"- Owner-clustered NB GLM IRR (with flagged): **{gfa_glm_with['irr']:.3f}** (p={gfa_glm_with['owner_clustered_p']:.4g}) | "
        f"(without flagged): **{gfa_glm_without['irr']:.3f}** (p={gfa_glm_without['owner_clustered_p']:.4g})",
        "",
        "## 2. Thermal vs. Electric EUI Split (All Eras & Pre-1940)",
        "",
        "| Exposure | Era | Outcome | Top Mean | IQR Mean | Rate Ratio | MW p | Perm p |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for exp_key in ("thermal_eui", "electric_eui"):
        for row in therm_vs_elec[exp_key]:
            if row["era"] not in ("all_eras", "pre-1940"):
                continue
            for out_k in ("all_open_c", "thermal_c", "nonthermal_c"):
                r = row[out_k]
                if not r.get("insufficient_n"):
                    rr = f"{r['rate_ratio_mean']:.2f}x" if r["rate_ratio_mean"] else "N/A"
                    md.append(
                        f"| `{exp_key}` | `{row['era']}` | `{out_k}` | {r['top_mean']:.4f} | {r['iqr_mean']:.4f} | "
                        f"{rr} | {r['mann_whitney_p']:.4g} | {r['permutation_p']:.4g} |"
                    )

    md.extend(
        [
            "",
            "## 3. Oil Delivery Sawtooth Check (CY2024 vs CY2025)",
            "",
            f"- Oil-heated audit buildings: **{oil_sawtooth_res['oil_heated_buildings_n']:,}** (2-yr panel: **{oil_sawtooth_res['oil_heated_2yr_panel_n']:,}**)",
            f"- `delivery_timing_artifact` (>40% YoY thermal swing & <15% electric swing): **{oil_sawtooth_res['delivery_timing_artifact_n']:,}**",
            f"- Pre-1940 2-yr averaged thermal EUI: RR = **{oil_sawtooth_res['all_buildings_2yr_avg_thermal_pre1940']['rate_ratio_mean']:.2f}x** "
            f"(MW p={oil_sawtooth_res['all_buildings_2yr_avg_thermal_pre1940']['mann_whitney_p']:.4g})",
            "",
            "## 4. Prospective Time Split (CY2024 EUI -> CY2025–2026 Newly Issued Class C Incidence)",
            "",
            f"- Newly issued CY2025–2026 Class C violations across audit BINs: **{payload['prospective_time_split']['total_prospective_2025_2026_class_c']:,}** "
            f"(vs pre-2025 legacy open stock: **{payload['prospective_time_split']['total_legacy_pre2025_open_class_c']:,}**)",
            f"- Owner-clustered NB GLM (CY2025–2026 incidence ~ CY2024 Site EUI): IRR = **{prosp_glm_site['irr']:.3f}** (p={prosp_glm_site['owner_clustered_p']:.4g})",
            f"- Owner-clustered NB GLM (CY2025–2026 incidence ~ CY2024 Thermal EUI): IRR = **{prosp_glm_thermal['irr']:.3f}** (p={prosp_glm_thermal['owner_clustered_p']:.4g})",
        ]
    )
    (v2_out_dir / "rt3_physics.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[OK] Wrote RT-3 physics outputs to {v2_out_dir}")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RT-3 Physics Falsification.")
    add_boro_argument(parser)
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v1-out-dir", type=Path, default=REPO_ROOT / "data" / "out")
    parser.add_argument("--v2-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2-2026-12-11")
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    args = parser.parse_args(argv)
    run_rt3_physics(
        v1_raw_dir=args.v1_raw_dir.resolve(),
        v1_out_dir=args.v1_out_dir.resolve(),
        v2_raw_dir=args.v2_raw_dir.resolve(),
        v2_out_dir=args.v2_out_dir.resolve(),
        boro=args.boro,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
