"""v3 Citywide Holdout Replication Invariant Suite (Zero Bronx Leakage, Frozen Classifier, Underpowered Cutoffs)."""

from __future__ import annotations

import json
from pathlib import Path

import polars as pl
import pytest

from src.receipts import sha256_file, verify_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent
V3_RAW_DIR = REPO_ROOT / "data" / "raw" / "v3_citywide"
V3_OUT_DIR = REPO_ROOT / "data" / "out" / "v3_citywide"

FROZEN_STATUTE_CLASSIFIER_SHA256 = "4be5d01e983675668844419a8739e7103ce4e21dfee1f474b42384b13406ba80"
FROZEN_REPLICATION_PREDICTIONS_SHA256 = "4be10991937d645f0f301f962e68eafefdec5ee02c193e827de9c60fcf0c916f"


def test_v3_frozen_classifier_and_predictions_unchanged() -> None:
    """Frozen src/statute_classifier.py and REPLICATION_PREDICTIONS.md match pre-v3 SHA-256 hashes."""
    assert sha256_file(REPO_ROOT / "src" / "statute_classifier.py") == FROZEN_STATUTE_CLASSIFIER_SHA256
    assert sha256_file(REPO_ROOT / "REPLICATION_PREDICTIONS.md") == FROZEN_REPLICATION_PREDICTIONS_SHA256


def test_v3_citywide_manifests_and_upstream_integrity() -> None:
    """All 7 upstream manifests + v3_citywide raw & output manifests verify cleanly."""
    for m_path in (
        REPO_ROOT / "data" / "raw" / "2026-12-11" / "manifest.json",
        REPO_ROOT / "data" / "out" / "manifest.json",
        REPO_ROOT / "data" / "raw" / "v2-2026-12-11" / "manifest.json",
        REPO_ROOT / "data" / "out" / "v2" / "manifest.json",
        REPO_ROOT / "data" / "raw" / "v2_1-2026-12-11" / "manifest.json",
        REPO_ROOT / "data" / "out" / "v2_1" / "manifest.json",
        REPO_ROOT / "data" / "out" / "v2_1b" / "manifest.json",
    ):
        verify_manifest(m_path, base_dir=m_path.parent)

    if not (V3_RAW_DIR / "manifest.json").is_file() or not (V3_OUT_DIR / "manifest.json").is_file():
        pytest.skip("v3_citywide outputs not yet generated")

    v2_raw_payload = verify_manifest(REPO_ROOT / "data" / "raw" / "v2-2026-12-11" / "manifest.json")
    v3_raw_payload = verify_manifest(V3_RAW_DIR / "manifest.json", base_dir=V3_RAW_DIR)
    verify_manifest(V3_OUT_DIR / "manifest.json", base_dir=V3_OUT_DIR)

    v2_entries = {e["path"]: e for e in v2_raw_payload["entries"]}
    v3_entries = {e["path"]: e for e in v3_raw_payload["entries"]}
    for shared in ("dob_cbl_2026.parquet", "hpd_contacts.parquet"):
        assert v3_entries[shared]["sha256"] == v2_entries[shared]["sha256"]


def test_v3_zero_bronx_leakage_in_holdout_pools() -> None:
    """Holdout raw manifest and pooled outputs contain strictly MN/BK/QN/SI (zero Bronx boro=2 rows)."""
    if not (V3_OUT_DIR / "citywide_replication_summary.json").is_file():
        pytest.skip("v3_citywide outputs not yet generated")

    raw_manifest = json.loads((V3_RAW_DIR / "manifest.json").read_text(encoding="utf-8"))
    raw_paths = [e["path"] for e in raw_manifest["entries"]]
    assert not any("bronx" in p.lower() for p in raw_paths), f"Bronx file found in v3_citywide raw manifest: {raw_paths}"

    summary = json.loads((V3_OUT_DIR / "citywide_replication_summary.json").read_text(encoding="utf-8"))
    assert summary["holdout_boros"] == [1, 3, 4, 5]
    assert summary["bronx_excluded_from_holdout"] is True

    for pq_name in (
        "pooled_holdout_building_physics.parquet",
        "pooled_holdout_campus_entities.parquet",
        "pooled_holdout_nonfilers.parquet",
    ):
        df = pl.read_parquet(V3_OUT_DIR / pq_name)
        assert df.height > 0
        assert df.filter(pl.col("boro") == 2).height == 0, f"Bronx boro==2 leaked into {pq_name}"
        if "bbl_10" in df.columns:
            assert df.filter(pl.col("bbl_10").cast(pl.Utf8).str.starts_with("2")).height == 0
        if "bin_7" in df.columns and "bbl_10" in df.columns:
            assert (
                df.filter(
                    pl.col("bin_7").cast(pl.Utf8).str.starts_with("2")
                    & pl.col("bbl_10").cast(pl.Utf8).str.starts_with("2")
                ).height
                == 0
            )


def test_v3_underpowered_cutoff_and_h3_retraction() -> None:
    """Enforce locked <50 pre-1940 filers or <15 ID portfolios underpowered cutoff & H3 retraction."""
    if not (V3_OUT_DIR / "citywide_replication_summary.json").is_file():
        pytest.skip("v3_citywide outputs not yet generated")

    summary = json.loads((V3_OUT_DIR / "citywide_replication_summary.json").read_text(encoding="utf-8"))
    verdicts = summary["verdicts"]
    assert verdicts["H3"]["status"] == "RETRACTED"
    for h in ("H1", "H2", "H4"):
        assert verdicts[h]["status"] in ("PASS", "FAIL", "MIXED")

    for b_str, m in summary["by_borough"].items():
        b = int(b_str)
        expected_under = m["pre1940_filers_n"] < 50 or m["id_owner_portfolios_cont"] < 15
        assert m["is_underpowered"] == expected_under
        if expected_under:
            assert b in verdicts["underpowered_boros"]
            assert b not in verdicts["powered_boros"]
        else:
            assert b in verdicts["powered_boros"]

    assert verdicts["powered_boros"] == [1, 3, 4]
    assert verdicts["underpowered_boros"] == [5]
    assert summary["pooled_holdout"]["h4"]["elec_strict_pre1940"]["n_pre1940"] > 0
    for b in (1, 3, 4):
        assert summary["by_borough"][str(b)]["h4"]["elec_strict_pre1940_n"] > 0
