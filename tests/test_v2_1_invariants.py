"""v2.1 Micro-Audit Invariant Suite (Conditional Poisson FE, Non-Filers, Electric Subset, Campus Dedup)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import duckdb
import numpy as np
import polars as pl
import pytest

from src.receipts import verify_manifest
from src.rt2b_within_owner_fe import fit_conditional_poisson_fe

REPO_ROOT = Path(__file__).resolve().parent.parent
V1_RAW_DIR = REPO_ROOT / "data" / "raw" / "2026-12-11"
V1_OUT_DIR = REPO_ROOT / "data" / "out"
V2_RAW_DIR = REPO_ROOT / "data" / "raw" / "v2-2026-12-11"
V2_OUT_DIR = REPO_ROOT / "data" / "out" / "v2"
V2_1_RAW_DIR = REPO_ROOT / "data" / "raw" / "v2_1-2026-12-11"
V2_1_OUT_DIR = REPO_ROOT / "data" / "out" / "v2_1"


def test_v2_1_manifests_and_upstream_immutability() -> None:
    """v1, v2, and v2.1 raw + output manifests verify cleanly."""
    if not (V2_1_OUT_DIR / "manifest.json").is_file():
        pytest.skip("v2.1 outputs not yet generated")
    verify_manifest(V1_RAW_DIR / "manifest.json", base_dir=V1_RAW_DIR)
    verify_manifest(V1_OUT_DIR / "manifest.json", base_dir=V1_OUT_DIR)
    verify_manifest(V2_RAW_DIR / "manifest.json", base_dir=V2_RAW_DIR)
    verify_manifest(V2_OUT_DIR / "manifest.json", base_dir=V2_OUT_DIR)
    verify_manifest(V2_1_RAW_DIR / "manifest.json", base_dir=V2_1_RAW_DIR)
    v2_1_payload = verify_manifest(V2_1_OUT_DIR / "manifest.json", base_dir=V2_1_OUT_DIR)
    assert v2_1_payload["run_metadata"]["git_commit"]
    assert v2_1_payload["run_metadata"]["v2_tag_commit"]


def test_rt2b_conditional_poisson_fe_synthetic() -> None:
    """Wooldridge (1999) Conditional Poisson FE QML recovers true beta on overdispersed clustered panel."""
    rng = np.random.default_rng(123)
    n_groups = 120
    true_beta = 0.45
    groups = []
    exposures = []
    x_list = []
    y_list = []
    for g in range(n_groups):
        alpha_g = rng.normal(0.0, 0.8)  # portfolio fixed effect
        n_b = int(rng.integers(3, 8))
        for _ in range(n_b):
            u = float(rng.integers(20, 80))
            x_val = float(rng.integers(0, 2))
            # Overdispersed NB2-like draw via Gamma-Poisson mixture
            lam = u * math.exp(-3.0 + alpha_g + true_beta * x_val)
            gamma_mult = rng.gamma(shape=2.0, scale=0.5)
            y_val = float(rng.poisson(lam * gamma_mult))
            groups.append(f"G_{g:03d}")
            exposures.append(u)
            x_list.append([x_val])
            y_list.append(y_val)

    res = fit_conditional_poisson_fe(
        y=np.array(y_list),
        exposure=np.array(exposures),
        X=np.array(x_list),
        groups=np.array(groups),
        col_names=["x_bin"],
        require_binary_variation=True,
        n_boot=100,
        seed=42,
    )
    assert res["converged"]
    assert abs(res["beta"] - true_beta) < 0.15
    assert math.isfinite(res["se_qml"]) and res["se_qml"] > 0
    assert res["boot_ci95_low"] < res["irr"] < res["boot_ci95_high"]


def test_rt1b_nonfiler_exact_reconciliation() -> None:
    """473 single-bldg MF + 1,802 campus + 159 other == 2,434 total CBL non-filers."""
    if not (V2_1_OUT_DIR / "rt1b_nonfiler_verify.json").is_file():
        pytest.skip("v2.1 outputs not yet generated")
    rt1b = json.loads((V2_1_OUT_DIR / "rt1b_nonfiler_verify.json").read_text(encoding="utf-8"))
    rec = rt1b["reconciliation"]
    assert rec["single_bldg_mf_3plus"] == 473
    assert rec["campus_multibldg"] == 1802
    assert rec["other_non_mf_non_campus"] == 159
    assert rec["single_bldg_mf_3plus"] + rec["campus_multibldg"] + rec["other_non_mf_non_campus"] == rec["total_cbl_ll84_nonfilers"]

    pre_csv = pl.read_csv(V2_1_OUT_DIR / "pre1940_nonfilers_classified.csv")
    assert pre_csv.height == 178
    other_csv = pl.read_csv(V2_1_OUT_DIR / "nonfilers_159_other.csv")
    assert other_csv.height == 159


def test_rt3b_meter_enum_and_nonthermal_reconciliation() -> None:
    """Meter enumeration sums to 3,324; non-thermal 5-bucket sum equals total non-thermal open Class C."""
    if not (V2_1_OUT_DIR / "rt3b_electric_subset.json").is_file():
        pytest.skip("v2.1 outputs not yet generated")
    enum_df = pl.read_csv(V2_1_OUT_DIR / "ll84_electric_meter_enum.csv")
    assert int(enum_df["n_buildings"].sum()) == 3324

    rt3b = json.loads((V2_1_OUT_DIR / "rt3b_electric_subset.json").read_text(encoding="utf-8"))
    decomp = pl.read_csv(V2_1_OUT_DIR / "rt3b_nonthermal_decomp.csv")
    assert int(decomp["total_open_class_c"].sum()) == rt3b["nonthermal_decomposition_pre1940"]["total_nonthermal_open_class_c"]


def test_campus_zero_double_counting() -> None:
    """Strict zero double-counting of campus units, BINs, BBLs, or HPD violations + 137.59M GFA lock."""
    if not (V2_1_OUT_DIR / "campus_entities.parquet").is_file():
        pytest.skip("v2.1 outputs not yet generated")
    entities = pl.read_parquet(V2_1_OUT_DIR / "campus_entities.parquet")
    bins = pl.read_parquet(V2_1_OUT_DIR / "campus_entity_bins.parquet")

    # 1. Strictly 1:1 bin_7 -> campus_entity_id
    assert bins["bin_7"].n_unique() == bins.height
    assert int(entities["n_distinct_bins"].sum()) == bins.height

    # 2. Zero duplicate bbl_10 across entities
    all_bbls = [b for s in entities["member_bbls"].to_list() if s for b in s.split(";") if b]
    assert len(all_bbls) == len(set(all_bbls)), "Duplicate BBL across campus entities!"

    # 3. Reconcile deduplicated GFA to v2's 137.59M sq ft baseline
    dedup_gfa = float(entities["dedup_gfa_sqft"].sum())
    assert abs(dedup_gfa - 137_590_000.0) < 20_000.0

    # 4. Reconcile BIN-summed open Class C to raw HPD for assigned campus BINs
    con = duckdb.connect(":memory:")
    try:
        raw_c = con.execute(
            f"""
            SELECT SUM(CASE WHEN UPPER(TRIM(COALESCE(h.class, ''))) = 'C'
                                 AND LOWER(TRIM(COALESCE(h.violationstatus, ''))) = 'open'
                            THEN 1 ELSE 0 END)
            FROM read_parquet('{(V1_RAW_DIR / "hpd_bronx.parquet").resolve().as_posix()}') h
            JOIN read_parquet('{(V2_1_OUT_DIR / "campus_entity_bins.parquet").resolve().as_posix()}') b
              ON REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(h.bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') = b.bin_7
            """
        ).fetchone()[0]
    finally:
        con.close()
    assert int(entities["open_class_c"].sum()) == int(raw_c)
