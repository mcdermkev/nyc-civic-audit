"""v2.1b Closing Checks Invariant Suite (Campus Jurisdiction + Within-Owner Variance + Ops Cross-Owner)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from src.receipts import verify_manifest
from src.rt2c_variance_check import anova_variance_decomposition

REPO_ROOT = Path(__file__).resolve().parent.parent
V1_OUT_DIR = REPO_ROOT / "data" / "out"
V2_OUT_DIR = REPO_ROOT / "data" / "out" / "v2"
V2_1_OUT_DIR = REPO_ROOT / "data" / "out" / "v2_1"
V2_1B_OUT_DIR = REPO_ROOT / "data" / "out" / "v2_1b"


def test_v2_1b_manifests_and_upstream_immutability() -> None:
    """v1, v2, v2.1, and v2.1b output manifests verify cleanly."""
    if not (V2_1B_OUT_DIR / "manifest.json").is_file():
        pytest.skip("v2.1b outputs not yet generated")
    verify_manifest(V1_OUT_DIR / "manifest.json", base_dir=V1_OUT_DIR)
    verify_manifest(V2_OUT_DIR / "manifest.json", base_dir=V2_OUT_DIR)
    verify_manifest(V2_1_OUT_DIR / "manifest.json", base_dir=V2_1_OUT_DIR)
    v2_1b = verify_manifest(V2_1B_OUT_DIR / "manifest.json", base_dir=V2_1B_OUT_DIR)
    assert v2_1b["run_metadata"]["git_commit"]


def test_campus_jurisdiction_exact_reconciliation() -> None:
    """Strata reconcile to 408 entities, 134,232 units, 13,323 open Class C, and separate ownertype X."""
    if not (V2_1B_OUT_DIR / "campus_jurisdiction_entities.parquet").is_file():
        pytest.skip("v2.1b outputs not yet generated")

    df = pl.read_parquet(V2_1B_OUT_DIR / "campus_jurisdiction_entities.parquet")
    assert df.height == 408
    assert df["campus_entity_id"].n_unique() == 408
    assert int(df["dedup_unitsres"].sum()) == 134232
    assert int(df["open_class_c"].sum()) == 13323

    camp2 = json.loads((V2_1B_OUT_DIR / "campus_profile_v2.json").read_text(encoding="utf-8"))
    assert camp2["h3_verdict"] in ("H3_STANDS", "H3_RETRACTED_JURISDICTION_ARTIFACT")
    by_s = {r["stratum"]: r for r in camp2["stratum_results"]}
    assert (
        by_s["public_nycha_city"]["n_entities"]
        + by_s["coop_condo"]["n_entities"]
        + by_s["private_rental"]["n_entities"]
        == 408
    )
    assert (
        by_s["private_rental_market"]["n_entities"]
        + by_s["private_rental_tax_exempt_x_hdfc"]["n_entities"]
        == by_s["private_rental"]["n_entities"]
    )


def test_rt2c_variance_and_ops_cross_owner() -> None:
    """ANOVA decomposition covers 312 owner portfolios (1,887 buildings) and 74 ops portfolios."""
    syn = anova_variance_decomposition(
        np.array([1.0, 1.0, 3.0, 3.0]),
        np.array(["A", "A", "B", "B"]),
        "synthetic",
    )
    assert syn["within_sd"] == 0.0
    assert syn["icc"] == 1.0

    if not (V2_1B_OUT_DIR / "rt2c_variance_check.json").is_file():
        pytest.skip("v2.1b outputs not yet generated")
    rt2c = json.loads((V2_1B_OUT_DIR / "rt2c_variance_check.json").read_text(encoding="utf-8"))
    owner312 = next(v for v in rt2c["variance_decompositions"] if v["cohort"] == "owner_312_identifying_cont")
    assert owner312["n_portfolios"] == 312
    assert owner312["n_buildings"] == 1887
    assert 0.0 <= owner312["icc"] <= 1.0

    ops_df = pl.read_csv(V2_1B_OUT_DIR / "ops_cross_owner_dist.csv")
    assert ops_df.height == 74
    assert 0.0 <= rt2c["ops_cross_owner_74_summary"]["share_spanning_ge_2_owners"] <= 1.0
