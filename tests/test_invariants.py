"""Fail-closed invariant test suite for nyc-civic-audit (Bronx pilot)."""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import duckdb
import polars as pl
import pytest

from src.ll97 import (
    COEFF_DISTRICT_STEAM_KBTU,
    COEFF_ELECTRICITY_KWH_2024_2029,
    COEFF_FUEL_OIL_2_KBTU,
    COEFF_FUEL_OIL_4_KBTU,
    COEFF_NATURAL_GAS_KBTU,
    MULTIFAMILY_LIMIT_2024_2029_TCO2E_PER_SQFT,
    compute_ll97_emissions,
)
from src.receipts import ManifestVerificationError, make_entry, sha256_file, verify_manifest, write_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "data" / "out"
SPEC_PATH = REPO_ROOT / "EXPERIMENT_SPEC.md"
SQL_PATH = REPO_ROOT / "sql" / "build_audit.sql"


def _require_outputs() -> tuple[Path, dict]:
    out_manifest = OUT_DIR / "manifest.json"
    summary_path = OUT_DIR / "audit_summary.json"
    if not out_manifest.is_file() or not summary_path.is_file():
        pytest.fail("Outputs missing: run ingest.py, profile_raw.py, and build_audit.py first.")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    raw_dir = Path(summary["raw_dir"])
    return raw_dir, summary


def test_1_manifest_sha256_integrity(tmp_path: Path) -> None:
    """1. manifest.json SHA-256 integrity for all raw and output files (and fail-closed on tamper)."""
    raw_dir, summary = _require_outputs()
    raw_manifest_path = raw_dir / "manifest.json"
    out_manifest_path = OUT_DIR / "manifest.json"

    raw_payload = verify_manifest(raw_manifest_path, base_dir=raw_dir)
    out_payload = verify_manifest(out_manifest_path, base_dir=OUT_DIR)

    assert SPEC_PATH.is_file(), "EXPERIMENT_SPEC.md missing"
    spec_sha = sha256_file(SPEC_PATH)
    assert raw_payload.get("spec_sha256") == spec_sha
    assert out_payload.get("spec_sha256") == spec_sha
    assert summary["raw_manifest_sha256"] == sha256_file(raw_manifest_path)

    # Verify fail-closed behavior on tampered artifact
    sample_file = tmp_path / "sample.txt"
    sample_file.write_text("original", encoding="utf-8")
    manifest_tmp = tmp_path / "manifest.json"
    write_manifest(manifest_tmp, [make_entry(sample_file, tmp_path, source="unit-test")])
    verify_manifest(manifest_tmp, base_dir=tmp_path)

    sample_file.write_text("tampered", encoding="utf-8")
    with pytest.raises(ManifestVerificationError):
        verify_manifest(manifest_tmp, base_dir=tmp_path)


def test_2_zero_bin_duplicates_and_no_fanout() -> None:
    """2. Zero BIN duplicates in bronx_bin_audit.parquet and row_count <= covered_building_count."""
    raw_dir, summary = _require_outputs()
    audit_df = pl.read_parquet(OUT_DIR / "bronx_bin_audit.parquet")
    excl_df = pl.read_parquet(OUT_DIR / "exclusion_ledger.parquet")

    assert audit_df.height > 0, "bronx_bin_audit.parquet is empty"
    assert audit_df["bin_7"].null_count() == 0, "Null bin_7 in bronx_bin_audit.parquet"
    assert audit_df["bin_7"].n_unique() == audit_df.height, "Duplicate bin_7 found in bronx_bin_audit.parquet"
    assert audit_df.height <= summary["raw_bronx_multifamily_rows"]
    assert audit_df.height <= excl_df.filter(pl.col("bin_7").is_not_null())["bin_7"].n_unique()

    cbl_path = raw_dir / "dob_cbl_2026.parquet"
    if cbl_path.is_file():
        cbl_df = pl.read_parquet(cbl_path)
        bronx_cbl_bins = cbl_df.filter(pl.col("bin_7").str.starts_with("2"))["bin_7"].n_unique()
        assert audit_df.height <= bronx_cbl_bins, (
            f"Audit count {audit_df.height} exceeds CBL covered Bronx BINs {bronx_cbl_bins}"
        )


def test_3_zero_multi_building_pluto_lots() -> None:
    """3. Zero multi-building PLUTO lots (numbldgs > 1) in bronx_bin_audit.parquet."""
    _require_outputs()
    audit_df = pl.read_parquet(OUT_DIR / "bronx_bin_audit.parquet")

    assert audit_df["pluto_numbldgs"].null_count() == 0
    assert (audit_df["pluto_numbldgs"] == 1).all(), "Non-single-building PLUTO lot leaked into bronx_bin_audit"
    assert (audit_df["pluto_unitsres"] > 0).all(), "Zero/negative unit building leaked into bronx_bin_audit"


def test_4_exclusion_ledger_exact_reconciliation() -> None:
    """4. included + sum(excluded_by_reason) == raw_bronx_multifamily_rows (exact integer reconciliation)."""
    raw_dir, summary = _require_outputs()
    excl_df = pl.read_parquet(OUT_DIR / "exclusion_ledger.parquet")
    audit_df = pl.read_parquet(OUT_DIR / "bronx_bin_audit.parquet")
    campus_df = pl.read_parquet(OUT_DIR / "bronx_campus_ledger.parquet")

    # Independent count directly from raw LL84 parquet
    con = duckdb.connect(":memory:")
    try:
        raw_mf_count = con.execute(
            f"""
            SELECT COUNT(*)
            FROM read_parquet('{(raw_dir / "ll84_bronx.parquet").resolve().as_posix()}')
            WHERE TRY_CAST(report_year AS INTEGER) = {int(summary['report_year'])}
              AND (
                  UPPER(TRIM(COALESCE(borough, ''))) = 'BRONX'
                  OR (
                      NULLIF(TRIM(COALESCE(borough, '')), '') IS NULL
                      AND (
                          TRIM(COALESCE(nyc_borough_block_and_lot, '')) LIKE '2%'
                          OR TRIM(COALESCE(nyc_building_identification, '')) LIKE '2%'
                      )
                  )
              )
              AND LOWER(TRIM(COALESCE(NULLIF(NULLIF(TRIM(primary_property_type), ''), 'Not Available'), primary_property_type_self))) = 'multifamily housing'
            """
        ).fetchone()[0]
    finally:
        con.close()

    assert excl_df.height == int(raw_mf_count)
    assert summary["raw_bronx_multifamily_rows"] == int(raw_mf_count)

    included_rows = excl_df.filter(pl.col("exclusion_reason") == "included").height
    excluded_rows = excl_df.filter(pl.col("exclusion_reason") != "included").height
    assert included_rows + excluded_rows == int(raw_mf_count)
    assert included_rows == audit_df.height

    campus_expected = excl_df.filter(
        pl.col("exclusion_reason").is_in(
            ["campus_parent_or_child", "multi_bin_string", "pluto_multi_building_lot"]
        )
    ).height
    assert campus_df.height == campus_expected


def test_5_hpd_bin_reconciliation() -> None:
    """5. HPD aggregation reconciles to raw Bronx BIN-level Class C totals for included BINs."""
    raw_dir, _ = _require_outputs()
    audit_df = pl.read_parquet(OUT_DIR / "bronx_bin_audit.parquet")
    hpd_path = (raw_dir / "hpd_bronx.parquet").resolve().as_posix()
    audit_path = (OUT_DIR / "bronx_bin_audit.parquet").resolve().as_posix()

    con = duckdb.connect(":memory:")
    try:
        row = con.execute(
            f"""
            WITH inc AS (
                SELECT bin_7, open_class_c, open_active_class_c, open_no_access_class_c, closed_class_c
                FROM read_parquet('{audit_path}')
            ),
            raw_agg AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                    SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C'
                                  AND LOWER(TRIM(COALESCE(violationstatus, ''))) = 'open'
                             THEN 1 ELSE 0 END) AS raw_open_c,
                    SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C'
                                  AND LOWER(TRIM(COALESCE(violationstatus, ''))) = 'open'
                                  AND NOT (UPPER(COALESCE(currentstatus, '')) LIKE '%NO ACCESS%')
                             THEN 1 ELSE 0 END) AS raw_open_active_c,
                    SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C'
                                  AND LOWER(TRIM(COALESCE(violationstatus, ''))) = 'open'
                                  AND (UPPER(COALESCE(currentstatus, '')) LIKE '%NO ACCESS%')
                             THEN 1 ELSE 0 END) AS raw_open_no_access_c,
                    SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C'
                                  AND LOWER(TRIM(COALESCE(violationstatus, ''))) IN ('close', 'closed')
                             THEN 1 ELSE 0 END) AS raw_closed_c
                FROM read_parquet('{hpd_path}')
                GROUP BY 1
            )
            SELECT
                SUM(inc.open_class_c) AS audit_open_c,
                SUM(COALESCE(r.raw_open_c, 0)) AS raw_open_c,
                SUM(inc.open_active_class_c) AS audit_active_c,
                SUM(COALESCE(r.raw_open_active_c, 0)) AS raw_active_c,
                SUM(inc.open_no_access_class_c) AS audit_no_access_c,
                SUM(COALESCE(r.raw_open_no_access_c, 0)) AS raw_no_access_c,
                SUM(inc.closed_class_c) AS audit_closed_c,
                SUM(COALESCE(r.raw_closed_c, 0)) AS raw_closed_c,
                SUM(CASE WHEN inc.open_class_c != COALESCE(r.raw_open_c, 0) THEN 1 ELSE 0 END) AS per_bin_mismatches
            FROM inc
            LEFT JOIN raw_agg r ON inc.bin_7 = r.bin_7
            """
        ).fetchone()
    finally:
        con.close()

    audit_open_c, raw_open_c, audit_act, raw_act, audit_na, raw_na, audit_cl, raw_cl, mismatches = row
    assert int(mismatches) == 0
    assert int(audit_open_c) == int(raw_open_c)
    assert int(audit_act) == int(raw_act)
    assert int(audit_na) == int(raw_na)
    assert int(audit_cl) == int(raw_cl)
    assert int(audit_open_c) == int(audit_act) + int(audit_na)
    assert audit_df["open_class_c"].sum() == int(raw_open_c)


def test_6_ll97_deterministic_fuel_factors_synthetic(tmp_path: Path) -> None:
    """6. Deterministic LL97 fuel-factor recomputation passes unit tests on synthetic fixture buildings."""
    # Case A: All-electric building (1,000,000 kWh, 100,000 sqft)
    res_a = compute_ll97_emissions(electricity_kwh=1_000_000.0, gfa_sqft=100_000.0)
    expected_a = 1_000_000.0 * COEFF_ELECTRICITY_KWH_2024_2029
    assert math.isclose(res_a["recomputed_ghg_tco2e"], expected_a, rel_tol=1e-12)
    assert math.isclose(res_a["limit_2024_2029_tco2e"], 100_000.0 * MULTIFAMILY_LIMIT_2024_2029_TCO2E_PER_SQFT)
    assert res_a["overshoot_2024_2029_tco2e"] == 0.0

    # Case B: Natural gas + Fuel Oil #2 + Fuel Oil #4 + District Steam + Electricity (overshoot)
    res_b = compute_ll97_emissions(
        electricity_kwh=500_000.0,
        natural_gas_kbtu=4_000_000.0,
        fuel_oil_2_kbtu=2_000_000.0,
        fuel_oil_4_kbtu=1_000_000.0,
        district_steam_kbtu=500_000.0,
        gfa_sqft=50_000.0,
    )
    expected_b = (
        500_000.0 * COEFF_ELECTRICITY_KWH_2024_2029
        + 4_000_000.0 * COEFF_NATURAL_GAS_KBTU
        + 2_000_000.0 * COEFF_FUEL_OIL_2_KBTU
        + 1_000_000.0 * COEFF_FUEL_OIL_4_KBTU
        + 500_000.0 * COEFF_DISTRICT_STEAM_KBTU
    )
    limit_b = 50_000.0 * MULTIFAMILY_LIMIT_2024_2029_TCO2E_PER_SQFT
    assert math.isclose(res_b["recomputed_ghg_tco2e"], expected_b, rel_tol=1e-12)
    assert math.isclose(res_b["overshoot_2024_2029_tco2e"], expected_b - limit_b, rel_tol=1e-12)

    # Case C: Missing all fuels -> None
    res_c = compute_ll97_emissions(gfa_sqft=50_000.0)
    assert res_c["recomputed_ghg_tco2e"] is None

    # Verify SQL pipeline matches Python compute_ll97_emissions on synthetic fixture
    ll84_syn = pl.DataFrame(
        {
            "report_year": ["2025"],
            "property_id": ["9990001"],
            "property_name": ["Synthetic Building"],
            "parent_property_id": ["Not Applicable: Standalone Property"],
            "parent_property_name": ["Not Applicable: Standalone Property"],
            "borough": ["BRONX"],
            "address_1": ["100 TEST AVE"],
            "nyc_borough_block_and_lot": ["2024580090"],
            "nyc_building_identification": ["2002791"],
            "primary_property_type": ["Multifamily Housing"],
            "primary_property_type_self": ["Multifamily Housing"],
            "report_submission_date": ["2026-05-01"],
            "report_generation_date": ["2026-05-01"],
            "estimated_values_energy": ["No"],
            "alert_energy_meter_has_gaps": ["No"],
            "alert_energy_meter_has_less": ["No"],
            "number_of_buildings": ["1"],
            "year_built": ["1960"],
            "property_gfa_self_reported": ["50000"],
            "multifamily_housing_total": ["50"],
            "site_eui_kbtu_ft": ["120.0"],
            "weather_normalized_site_eui": ["120.0"],
            "total_location_based_ghg": [str(expected_b)],
            "electricity_use_grid_purchase_1": ["500000"],
            "electricity_use_grid_purchase": ["1706070.8165"],
            "natural_gas_use_kbtu": ["4000000"],
            "fuel_oil_2_use_kbtu": ["2000000"],
            "fuel_oil_4_use_kbtu": ["1000000"],
            "district_steam_use_kbtu": ["500000"],
            "fuel_oil_1_use_kbtu": ["Not Available"],
            "fuel_oil_5_6_use_kbtu": ["Not Available"],
            "diesel_2_use_kbtu": ["Not Available"],
            "propane_use_kbtu": ["Not Available"],
            "kerosene_use_kbtu": ["Not Available"],
        }
    )
    pluto_syn = pl.DataFrame(
        {
            "bbl": ["2024580090.00000000"],
            "borough": ["BX"],
            "address": ["100 TEST AVE"],
            "bldgclass": ["D1"],
            "ownername": ["TEST OWNER"],
            "numbldgs": ["1"],
            "unitsres": ["50"],
            "unitstotal": ["50"],
            "yearbuilt": ["1960"],
            "bldgarea": ["50000"],
            "resarea": ["50000"],
            "numfloors": ["6"],
        }
    )
    hpd_syn = pl.DataFrame(
        {
            "bin": ["2002791"],
            "class": ["C"],
            "violationstatus": ["Open"],
            "currentstatus": ["FIRST NO ACCESS TO RE- INSPECT VIOLATION"],
        }
    )
    con = duckdb.connect(":memory:")
    try:
        con.execute("SET VARIABLE target_year = 2025")
        con.register("raw_ll84", ll84_syn)
        con.register("raw_pluto", pluto_syn)
        con.register("raw_hpd", hpd_syn)
        con.execute(
            """
            CREATE OR REPLACE TEMP VIEW raw_cbl AS
            SELECT CAST(NULL AS VARCHAR) AS bin_7, CAST(NULL AS VARCHAR) AS bbl_10,
                   CAST(NULL AS VARCHAR) AS ll97_pathway_col_c, CAST(NULL AS VARCHAR) AS ll97_pathway_col_d,
                   CAST(NULL AS VARCHAR) AS ll84_coverage_col_e, CAST(NULL AS VARCHAR) AS ll84_coverage_col_f
            WHERE 1=0
            """
        )
        con.execute(SQL_PATH.read_text(encoding="utf-8"))
        row = con.execute(
            "SELECT ll97_ghg_recomputed_tco2e, ll97_overshoot_2024_2029_tco2e, open_no_access_class_c, open_active_class_c FROM bronx_bin_audit"
        ).fetchone()
    finally:
        con.close()

    assert math.isclose(float(row[0]), expected_b, rel_tol=1e-9)
    assert math.isclose(float(row[1]), expected_b - limit_b, rel_tol=1e-9)
    assert int(row[2]) == 1
    assert int(row[3]) == 0


def test_7_implausible_eui_pivot_threshold_evaluated() -> None:
    """7. Implausible EUI outlier share is computed and explicitly evaluated against the 25% pivot threshold."""
    _, summary = _require_outputs()
    audit_df = pl.read_parquet(OUT_DIR / "bronx_bin_audit.parquet")

    assert audit_df["site_eui_kbtu_ft"].null_count() == 0
    assert (audit_df["site_eui_kbtu_ft"] > 0).all()
    assert (audit_df["site_eui_kbtu_ft"] <= 1000.0).all()

    pivot = summary["pivot_audit"]
    assert pivot["pivot_threshold"] == 0.25
    assert pivot["apparent_top_decile_n"] > 0
    assert 0.0 <= pivot["strict_defect_share"] <= 1.0
    assert isinstance(pivot["pivot_triggered"], bool)
    assert pivot["pivot_triggered"] == (pivot["strict_defect_share"] > 0.25)
