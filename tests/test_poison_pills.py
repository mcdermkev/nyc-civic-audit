"""RT-4 Poison-Pill Mutation Suite & v2 Traceability Invariants."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import polars as pl
import pytest

from src.receipts import make_entry, verify_manifest, write_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent
SQL_PATH = REPO_ROOT / "sql" / "build_audit.sql"
V1_OUT_DIR = REPO_ROOT / "data" / "out"
V2_OUT_DIR = REPO_ROOT / "data" / "out" / "v2"


def _write_clean_fixture(raw_dir: Path) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    ll84 = pl.DataFrame(
        {
            "report_year": ["2024"],
            "property_id": ["100001"],
            "property_name": ["Clean Test Bldg"],
            "parent_property_id": ["Not Applicable: Standalone Property"],
            "parent_property_name": ["Not Applicable: Standalone Property"],
            "borough": ["BRONX"],
            "address_1": ["10 TEST PL"],
            "nyc_borough_block_and_lot": ["2024580090"],
            "nyc_building_identification": ["2002791"],
            "primary_property_type": ["Multifamily Housing"],
            "primary_property_type_self": ["Multifamily Housing"],
            "report_submission_date": ["2025-05-01"],
            "report_generation_date": ["2025-05-01"],
            "estimated_values_energy": ["No"],
            "alert_energy_meter_has_gaps": ["No"],
            "alert_energy_meter_has_less": ["No"],
            "number_of_buildings": ["1"],
            "year_built": ["1935"],
            "property_gfa_self_reported": ["50000"],
            "multifamily_housing_total": ["50"],
            "site_eui_kbtu_ft": ["95.0"],
            "weather_normalized_site_eui": ["95.0"],
            "total_location_based_ghg": ["300.0"],
            "electricity_use_grid_purchase_1": ["200000"],
            "electricity_use_grid_purchase": ["682428"],
            "natural_gas_use_kbtu": ["4000000"],
            "fuel_oil_2_use_kbtu": ["Not Available"],
            "fuel_oil_4_use_kbtu": ["Not Available"],
            "district_steam_use_kbtu": ["Not Available"],
            "fuel_oil_1_use_kbtu": ["Not Available"],
            "fuel_oil_5_6_use_kbtu": ["Not Available"],
            "diesel_2_use_kbtu": ["Not Available"],
            "propane_use_kbtu": ["Not Available"],
            "kerosene_use_kbtu": ["Not Available"],
        }
    )
    pluto = pl.DataFrame(
        {
            "bbl": ["2024580090.00000000"],
            "borough": ["BX"],
            "address": ["10 TEST PL"],
            "bldgclass": ["C1"],
            "ownername": ["TEST LLC"],
            "numbldgs": ["1"],
            "unitsres": ["50"],
            "unitstotal": ["50"],
            "yearbuilt": ["1935"],
            "bldgarea": ["50000"],
            "resarea": ["50000"],
            "numfloors": ["6"],
        }
    )
    hpd = pl.DataFrame(
        {
            "violationid": ["9000001"],
            "bin": ["2002791"],
            "class": ["C"],
            "violationstatus": ["Open"],
            "currentstatus": ["NOV SENT OUT"],
        }
    )
    ll84.write_parquet(raw_dir / "ll84_bronx.parquet")
    pluto.write_parquet(raw_dir / "pluto_bronx.parquet")
    hpd.write_parquet(raw_dir / "hpd_bronx.parquet")

    entries = [
        make_entry(raw_dir / "ll84_bronx.parquet", raw_dir, source="fixture"),
        make_entry(raw_dir / "pluto_bronx.parquet", raw_dir, source="fixture"),
        make_entry(raw_dir / "hpd_bronx.parquet", raw_dir, source="fixture"),
    ]
    write_manifest(raw_dir / "manifest.json", entries)


def _run_audit_cli(raw_dir: Path, out_dir: Path, custom_sql: Path | None = None) -> subprocess.CompletedProcess[str]:
    cmd = [
        sys.executable,
        "-m",
        "src.build_audit",
        "--raw-dir",
        str(raw_dir),
        "--out-dir",
        str(out_dir),
        "--year",
        "2024",
        "--strict-guards",
    ]
    if custom_sql is not None:
        cmd.extend(["--custom-sql", str(custom_sql)])
    return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def test_poison_clean_fixture_baseline(tmp_path: Path) -> None:
    """Clean synthetic fixture succeeds under --strict-guards."""
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "out"
    _write_clean_fixture(raw_dir)
    proc = _run_audit_cli(raw_dir, out_dir)
    assert proc.returncode == 0, f"Clean fixture failed: {proc.stderr}"
    assert (out_dir / "manifest.json").is_file()


def test_poison_err_campus_fanout(tmp_path: Path) -> None:
    """1. ERR_CAMPUS_FANOUT: duplicate BBL in PLUTO fails closed with zero output artifacts."""
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "out"
    _write_clean_fixture(raw_dir)
    pluto = pl.read_parquet(raw_dir / "pluto_bronx.parquet")
    pl.concat([pluto, pluto]).write_parquet(raw_dir / "pluto_bronx.parquet")
    write_manifest(
        raw_dir / "manifest.json",
        [make_entry(raw_dir / f, raw_dir, source="fixture") for f in ("ll84_bronx.parquet", "pluto_bronx.parquet", "hpd_bronx.parquet")],
    )
    proc = _run_audit_cli(raw_dir, out_dir)
    assert proc.returncode != 0
    assert "ERR_CAMPUS_FANOUT" in proc.stderr
    assert not out_dir.exists() or list(out_dir.iterdir()) == []


def test_poison_err_bbl_bin_swap(tmp_path: Path) -> None:
    """2. ERR_BBL_BIN_SWAP: borough prefix mismatch between BBL and BIN fails closed with zero output artifacts."""
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "out"
    _write_clean_fixture(raw_dir)
    ll84 = pl.read_parquet(raw_dir / "ll84_bronx.parquet").with_columns(
        pl.lit("3002791").alias("nyc_building_identification")
    )
    ll84.write_parquet(raw_dir / "ll84_bronx.parquet")
    write_manifest(
        raw_dir / "manifest.json",
        [make_entry(raw_dir / f, raw_dir, source="fixture") for f in ("ll84_bronx.parquet", "pluto_bronx.parquet", "hpd_bronx.parquet")],
    )
    proc = _run_audit_cli(raw_dir, out_dir)
    assert proc.returncode != 0
    assert "ERR_BBL_BIN_SWAP" in proc.stderr
    assert not out_dir.exists() or list(out_dir.iterdir()) == []


def test_poison_err_dup_violation_id(tmp_path: Path) -> None:
    """3. ERR_DUP_VIOLATION_ID: duplicate violationid in HPD fails closed with zero output artifacts."""
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "out"
    _write_clean_fixture(raw_dir)
    hpd = pl.read_parquet(raw_dir / "hpd_bronx.parquet")
    pl.concat([hpd, hpd]).write_parquet(raw_dir / "hpd_bronx.parquet")
    write_manifest(
        raw_dir / "manifest.json",
        [make_entry(raw_dir / f, raw_dir, source="fixture") for f in ("ll84_bronx.parquet", "pluto_bronx.parquet", "hpd_bronx.parquet")],
    )
    proc = _run_audit_cli(raw_dir, out_dir)
    assert proc.returncode != 0
    assert "ERR_DUP_VIOLATION_ID" in proc.stderr
    assert not out_dir.exists() or list(out_dir.iterdir()) == []


def test_poison_err_zero_unit_leak(tmp_path: Path) -> None:
    """4. ERR_ZERO_UNIT_LEAK: unitsres=0 sneaking into bronx_bin_audit fails closed with zero output artifacts."""
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "out"
    _write_clean_fixture(raw_dir)
    pluto = pl.read_parquet(raw_dir / "pluto_bronx.parquet").with_columns(pl.lit("0").alias("unitsres"))
    pluto.write_parquet(raw_dir / "pluto_bronx.parquet")
    write_manifest(
        raw_dir / "manifest.json",
        [make_entry(raw_dir / f, raw_dir, source="fixture") for f in ("ll84_bronx.parquet", "pluto_bronx.parquet", "hpd_bronx.parquet")],
    )
    leaky_sql = tmp_path / "leaky_zero_units.sql"
    leaky_sql.write_text(
        SQL_PATH.read_text(encoding="utf-8").replace(
            "WHEN j.flag_zero_units THEN 'zero_or_missing_units'",
            "WHEN FALSE THEN 'zero_or_missing_units'",
        ),
        encoding="utf-8",
    )
    proc = _run_audit_cli(raw_dir, out_dir, custom_sql=leaky_sql)
    assert proc.returncode != 0
    assert "ERR_ZERO_UNIT_LEAK" in proc.stderr
    assert not out_dir.exists() or list(out_dir.iterdir()) == []


def test_poison_err_negative_eui_leak(tmp_path: Path) -> None:
    """5. ERR_NEGATIVE_EUI_LEAK: site_eui<=0 sneaking into bronx_bin_audit fails closed with zero output artifacts."""
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "out"
    _write_clean_fixture(raw_dir)
    ll84 = pl.read_parquet(raw_dir / "ll84_bronx.parquet").with_columns(pl.lit("-5.0").alias("site_eui_kbtu_ft"))
    ll84.write_parquet(raw_dir / "ll84_bronx.parquet")
    write_manifest(
        raw_dir / "manifest.json",
        [make_entry(raw_dir / f, raw_dir, source="fixture") for f in ("ll84_bronx.parquet", "pluto_bronx.parquet", "hpd_bronx.parquet")],
    )
    leaky_sql = tmp_path / "leaky_neg_eui.sql"
    leaky_sql.write_text(
        SQL_PATH.read_text(encoding="utf-8").replace(
            "WHEN j.flag_implausible_eui THEN 'implausible_site_eui_le0_or_gt1000'",
            "WHEN FALSE THEN 'implausible_site_eui_le0_or_gt1000'",
        ),
        encoding="utf-8",
    )
    proc = _run_audit_cli(raw_dir, out_dir, custom_sql=leaky_sql)
    assert proc.returncode != 0
    assert "ERR_NEGATIVE_EUI_LEAK" in proc.stderr
    assert not out_dir.exists() or list(out_dir.iterdir()) == []


def test_poison_err_manifest_corrupt(tmp_path: Path) -> None:
    """6. ERR_MANIFEST_CORRUPT: 1-byte flip in a raw Parquet file fails closed with zero output artifacts."""
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "out"
    _write_clean_fixture(raw_dir)
    target = raw_dir / "ll84_bronx.parquet"
    data = bytearray(target.read_bytes())
    data[0] ^= 0xFF
    target.write_bytes(bytes(data))

    proc = _run_audit_cli(raw_dir, out_dir)
    assert proc.returncode != 0
    assert "ERR_MANIFEST_CORRUPT" in proc.stderr
    assert not out_dir.exists() or list(out_dir.iterdir()) == []


def test_v2_traceability_and_blind_gold_set() -> None:
    """RT-5: Verify v2 manifest, v1 anchor immutability, natural keys, and 150-row blind gold set."""
    v2_manifest = V2_OUT_DIR / "manifest.json"
    if not v2_manifest.is_file():
        pytest.skip("v2 outputs not yet generated")

    v1_payload = verify_manifest(V1_OUT_DIR / "manifest.json", base_dir=V1_OUT_DIR)
    v2_payload = verify_manifest(v2_manifest, base_dir=V2_OUT_DIR)
    assert v1_payload["spec_sha256"] == v2_payload["spec_sha256"]

    meta = v2_payload.get("run_metadata", {})
    assert meta.get("git_commit"), "Missing git_commit in v2 manifest"
    assert meta.get("snapshot_sha256"), "Missing snapshot_sha256 in v2 manifest"

    gold = pl.read_csv(V2_OUT_DIR / "gold_set_150_unlabeled.csv")
    assert gold.height == 150
    assert "statute_category" not in gold.columns
    assert "deterministic_label" not in gold.columns
    for req_col in ("violationid", "bin_7", "bbl_10", "novdescription"):
        assert req_col in gold.columns

    for pq_name in ("bin_clusters.parquet", "bin_complaint_yield.parquet", "rt3_building_physics.parquet"):
        df = pl.read_parquet(V2_OUT_DIR / pq_name)
        assert df["bin_7"].n_unique() == df.height, f"Duplicate bin_7 in {pq_name}"
        for key in ("property_id", "report_year", "bin_7", "bbl_10"):
            assert key in df.columns, f"Missing RT-5 key {key} in {pq_name}"
