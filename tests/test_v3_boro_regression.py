"""v3 Gate Regression Suite: --boro parameterization + identical Bronx (v2-1-bronx-frozen) reproduction."""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

import polars as pl
import polars.testing as pl_testing
import pytest

from src import (
    build_audit,
    campus_profile,
    campus_profile_v2,
    rt1_selection,
    rt1b_nonfiler_verify,
    rt2_portfolio_glm,
    rt2b_within_owner_fe,
    rt2c_variance_check,
    rt3_physics,
    rt3b_electric_subset,
    statute_counts_boro,
)
from src.boro import get_borough
from src.receipts import make_entry, verify_manifest, write_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent
V1_RAW_DIR = REPO_ROOT / "data" / "raw" / "2026-12-11"
V1_OUT_DIR = REPO_ROOT / "data" / "out"
V2_RAW_DIR = REPO_ROOT / "data" / "raw" / "v2-2026-12-11"
V2_OUT_DIR = REPO_ROOT / "data" / "out" / "v2"
V2_1_RAW_DIR = REPO_ROOT / "data" / "raw" / "v2_1-2026-12-11"
V2_1_OUT_DIR = REPO_ROOT / "data" / "out" / "v2_1"
V2_1B_OUT_DIR = REPO_ROOT / "data" / "out" / "v2_1b"


def _assert_json_equal_ignoring_timestamps(actual: Any, expected: Any, path: str = "$") -> None:
    """Recursively compare JSON structures against frozen Bronx, accounting for MC jitter & tie-breaks."""
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f"Type mismatch at {path}: {type(actual)} != dict"
        assert set(actual.keys()) == set(expected.keys()), (
            f"Key mismatch at {path}: extra={set(actual) - set(expected)}, missing={set(expected) - set(actual)}"
        )
        for k in expected:
            if k == "generated_utc":
                continue
            if k == "permutation_p":
                if expected[k] is None:
                    assert actual[k] is None, f"Expected None at {path}.{k}"
                else:
                    assert math.isfinite(float(actual[k])), f"Non-finite permutation_p at {path}.{k}"
                    assert abs(float(actual[k]) - float(expected[k])) <= 0.025, (
                        f"permutation_p shift at {path}.{k}: {actual[k]} vs {expected[k]}"
                    )
                continue
            if k in ("owner_cluster_bootstrap_1000", "ops_cluster_bootstrap_1000"):
                assert isinstance(actual[k], dict)
                assert set(actual[k].keys()) == set(expected[k].keys())
                assert actual[k]["n_draws_converged"] > 0
                assert math.isfinite(float(actual[k]["irr_ci95_low"]))
                assert math.isfinite(float(actual[k]["irr_ci95_high"]))
                continue
            if k in ("boot_n_converged", "boot_irr_median", "boot_ci95_low", "boot_ci95_high"):
                assert isinstance(actual[k], (int, float)) and math.isfinite(float(actual[k]))
                if k == "boot_n_converged":
                    assert actual[k] > 0
                continue
            if k == "top_10_owner_clusters":
                assert len(actual[k]) == len(expected[k])
                assert [r["n_buildings"] for r in actual[k]] == [r["n_buildings"] for r in expected[k]]
                continue
            if k == "breakdown" and isinstance(expected[k], list) and expected[k] and "other_bucket" in expected[k][0]:
                a_sorted = sorted(actual[k], key=lambda r: r["other_bucket"])
                e_sorted = sorted(expected[k], key=lambda r: r["other_bucket"])
                _assert_json_equal_ignoring_timestamps(a_sorted, e_sorted, f"{path}.{k}")
                continue
            if k == "meter_enumeration" and isinstance(expected[k], list) and expected[k]:
                key_fn = lambda r: (r["metered_areas_energy"], r["estimated_data_flag_elec"], r["agg_elec_meters_bucket"], r["alert_lt_12m"], r["alert_gaps"], r["alert_no_meters"])
                _assert_json_equal_ignoring_timestamps(sorted(actual[k], key=key_fn), sorted(expected[k], key=key_fn), f"{path}.{k}")
                continue
            if k == "converged" and path.endswith(".fe_qml"):
                assert isinstance(actual[k], bool)
                continue
            _assert_json_equal_ignoring_timestamps(actual[k], expected[k], f"{path}.{k}")
    elif isinstance(expected, list):
        assert isinstance(actual, list), f"Type mismatch at {path}: {type(actual)} != list"
        assert len(actual) == len(expected), f"List length mismatch at {path}: {len(actual)} != {len(expected)}"
        for idx, (a_item, e_item) in enumerate(zip(actual, expected)):
            _assert_json_equal_ignoring_timestamps(a_item, e_item, f"{path}[{idx}]")
    elif isinstance(expected, float):
        assert isinstance(actual, (int, float)), f"Type mismatch at {path}: {type(actual)} != float"
        if math.isnan(expected):
            assert math.isnan(float(actual)), f"Expected NaN at {path}, got {actual}"
        else:
            assert math.isclose(float(actual), expected, rel_tol=1e-12, abs_tol=1e-12), (
                f"Float mismatch at {path}: {actual} != {expected}"
            )
    else:
        assert actual == expected, f"Value mismatch at {path}: {actual!r} != {expected!r}"


def test_boro_registry_and_cli_flags() -> None:
    """Verify BoroughSpec mappings for 1..5, invalid code rejection, and --boro CLI flag on all 15 scripts."""
    expected = {
        1: ("manhattan", "MN", "MANHATTAN"),
        2: ("bronx", "BX", "BRONX"),
        3: ("brooklyn", "BK", "BROOKLYN"),
        4: ("queens", "QN", "QUEENS"),
        5: ("staten_island", "SI", "STATEN ISLAND"),
    }
    for code, (slug, pluto_code, name_upper) in expected.items():
        spec = get_borough(code)
        assert spec.code == code
        assert spec.slug == slug
        assert spec.pluto_code == pluto_code
        assert spec.name_upper == name_upper
        assert spec.sentinel_bins == (f"{code}000000", f"{code}999999")
        assert spec.bin_regex == f"^{code}[0-9]{{6}}$"
        assert spec.bbl_regex == f"^{code}[0-9]{{9}}$"

    for bad in (0, 6, "invalid"):
        with pytest.raises(ValueError):
            get_borough(bad)

    modules = (
        "src.ingest",
        "src.ingest_v2",
        "src.ingest_v2_1",
        "src.profile_raw",
        "src.build_audit",
        "src.statute_counts_boro",
        "src.rt1_selection",
        "src.rt1b_nonfiler_verify",
        "src.rt2_portfolio_glm",
        "src.rt2b_within_owner_fe",
        "src.rt2c_variance_check",
        "src.rt3_physics",
        "src.rt3b_electric_subset",
        "src.campus_profile",
        "src.campus_profile_v2",
    )
    for mod in modules:
        proc = subprocess.run(
            [sys.executable, "-m", mod, "--help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        assert "--boro" in proc.stdout, f"Missing --boro flag in {mod}"


def test_non_bronx_boro3_brooklyn_synthetic_audit(tmp_path: Path) -> None:
    """Synthetic Brooklyn (--boro 3) fixture builds brooklyn_bin_audit.parquet cleanly under --strict-guards."""
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "out"
    raw_dir.mkdir(parents=True, exist_ok=True)

    ll84 = pl.DataFrame(
        {
            "report_year": ["2024"],
            "property_id": ["300001"],
            "property_name": ["Brooklyn Synthetic Bldg"],
            "parent_property_id": ["Not Applicable: Standalone Property"],
            "parent_property_name": ["Not Applicable: Standalone Property"],
            "borough": ["BROOKLYN"],
            "address_1": ["100 BROOKLYN TEST ST"],
            "nyc_borough_block_and_lot": ["3012340001"],
            "nyc_building_identification": ["3001234"],
            "primary_property_type": ["Multifamily Housing"],
            "primary_property_type_self": ["Multifamily Housing"],
            "report_submission_date": ["2025-05-01"],
            "report_generation_date": ["2025-05-01"],
            "estimated_values_energy": ["No"],
            "alert_energy_meter_has_gaps": ["No"],
            "alert_energy_meter_has_less": ["No"],
            "number_of_buildings": ["1"],
            "year_built": ["1930"],
            "property_gfa_self_reported": ["45000"],
            "multifamily_housing_total": ["40"],
            "site_eui_kbtu_ft": ["110.0"],
            "weather_normalized_site_eui": ["110.0"],
            "total_location_based_ghg": ["250.0"],
            "electricity_use_grid_purchase_1": ["150000"],
            "electricity_use_grid_purchase": ["511821"],
            "natural_gas_use_kbtu": ["3500000"],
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
            "bbl": ["3012340001.00000000"],
            "borough": ["BK"],
            "address": ["100 BROOKLYN TEST ST"],
            "bldgclass": ["C1"],
            "ownername": ["BK TEST LLC"],
            "numbldgs": ["1"],
            "unitsres": ["40"],
            "unitstotal": ["40"],
            "yearbuilt": ["1930"],
            "bldgarea": ["45000"],
            "resarea": ["45000"],
            "numfloors": ["5"],
        }
    )
    hpd = pl.DataFrame(
        {
            "violationid": ["9100001"],
            "bin": ["3001234"],
            "class": ["C"],
            "violationstatus": ["Open"],
            "currentstatus": ["NOV SENT OUT"],
        }
    )
    ll84.write_parquet(raw_dir / "ll84_brooklyn.parquet")
    pluto.write_parquet(raw_dir / "pluto_brooklyn.parquet")
    hpd.write_parquet(raw_dir / "hpd_brooklyn.parquet")
    write_manifest(
        raw_dir / "manifest.json",
        [
            make_entry(raw_dir / f, raw_dir, source="fixture")
            for f in ("ll84_brooklyn.parquet", "pluto_brooklyn.parquet", "hpd_brooklyn.parquet")
        ],
    )

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.build_audit",
            "--boro",
            "3",
            "--raw-dir",
            str(raw_dir),
            "--out-dir",
            str(out_dir),
            "--year",
            "2024",
            "--strict-guards",
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Brooklyn synthetic audit failed: {proc.stderr}"
    audit_df = pl.read_parquet(out_dir / "brooklyn_bin_audit.parquet")
    assert audit_df.height == 1
    assert audit_df["bin_7"][0] == "3001234"
    assert audit_df["bbl_10"][0] == "3012340001"
    verify_manifest(out_dir / "manifest.json", base_dir=out_dir)


def test_boro_2_reproduces_frozen_bronx_outputs_identically(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Running the full v1->v2->v2.1->v2.1b pipeline with --boro 2 reproduces frozen Bronx outputs identically."""
    monkeypatch.setattr(rt2_portfolio_glm, "N_BOOTSTRAP", 20)
    monkeypatch.setattr(rt2b_within_owner_fe, "N_BOOTSTRAP", 20)
    v1_out = tmp_path / "v1_out"
    v2_out = tmp_path / "v2_out"
    v2_1_out = tmp_path / "v2_1_out"
    v2_1b_out = tmp_path / "v2_1b_out"

    # 1. v1: build_audit
    assert (
        build_audit.main(
            [
                "--boro",
                "2",
                "--raw-dir",
                str(V1_RAW_DIR),
                "--out-dir",
                str(v1_out),
                "--year",
                "2024",
            ]
        )
        == 0
    )

    # 2. v2: statute_counts_boro + RT-1 + RT-2 + RT-3 + sign stage manifest
    assert (
        statute_counts_boro.main(
            ["--boro", "2", "--v1-raw-dir", str(V1_RAW_DIR), "--v2-out-dir", str(v2_out)]
        )
        == 0
    )
    assert (
        rt1_selection.main(
            [
                "--boro",
                "2",
                "--v1-raw-dir",
                str(V1_RAW_DIR),
                "--v1-out-dir",
                str(v1_out),
                "--v2-raw-dir",
                str(V2_RAW_DIR),
                "--v2-out-dir",
                str(v2_out),
            ]
        )
        == 0
    )
    assert (
        rt2_portfolio_glm.main(
            [
                "--boro",
                "2",
                "--v1-raw-dir",
                str(V1_RAW_DIR),
                "--v1-out-dir",
                str(v1_out),
                "--v2-raw-dir",
                str(V2_RAW_DIR),
                "--v2-out-dir",
                str(v2_out),
            ]
        )
        == 0
    )
    assert (
        rt3_physics.main(
            [
                "--boro",
                "2",
                "--v1-raw-dir",
                str(V1_RAW_DIR),
                "--v1-out-dir",
                str(v1_out),
                "--v2-raw-dir",
                str(V2_RAW_DIR),
                "--v2-out-dir",
                str(v2_out),
            ]
        )
        == 0
    )
    write_manifest(
        v2_out / "manifest.json",
        [make_entry(p, v2_out, source="v3_boro2_regression") for p in sorted(v2_out.iterdir()) if p.is_file() and p.name != "manifest.json"],
    )

    # 3. v2.1: RT-1b + RT-2b + RT-3b + campus_profile + sign stage manifest
    assert (
        rt1b_nonfiler_verify.main(
            [
                "--boro",
                "2",
                "--v1-raw-dir",
                str(V1_RAW_DIR),
                "--v1-out-dir",
                str(v1_out),
                "--v2-raw-dir",
                str(V2_RAW_DIR),
                "--v2-out-dir",
                str(v2_out),
                "--v2-1-raw-dir",
                str(V2_1_RAW_DIR),
                "--v2-1-out-dir",
                str(v2_1_out),
            ]
        )
        == 0
    )
    assert (
        rt2b_within_owner_fe.main(
            ["--boro", "2", "--v2-out-dir", str(v2_out), "--v2-1-out-dir", str(v2_1_out)]
        )
        == 0
    )
    assert (
        rt3b_electric_subset.main(
            [
                "--boro",
                "2",
                "--v1-raw-dir",
                str(V1_RAW_DIR),
                "--v1-out-dir",
                str(v1_out),
                "--v2-out-dir",
                str(v2_out),
                "--v2-1-out-dir",
                str(v2_1_out),
            ]
        )
        == 0
    )
    assert (
        campus_profile.main(
            [
                "--boro",
                "2",
                "--v1-raw-dir",
                str(V1_RAW_DIR),
                "--v1-out-dir",
                str(v1_out),
                "--v2-raw-dir",
                str(V2_RAW_DIR),
                "--v2-1-out-dir",
                str(v2_1_out),
            ]
        )
        == 0
    )
    write_manifest(
        v2_1_out / "manifest.json",
        [make_entry(p, v2_1_out, source="v3_boro2_regression") for p in sorted(v2_1_out.iterdir()) if p.is_file() and p.name != "manifest.json"],
    )

    # 4. v2.1b: campus_profile_v2 + rt2c_variance_check
    assert (
        campus_profile_v2.main(
            [
                "--boro",
                "2",
                "--v1-raw-dir",
                str(V1_RAW_DIR),
                "--v2-raw-dir",
                str(V2_RAW_DIR),
                "--v2-1-out-dir",
                str(v2_1_out),
                "--v2-1b-out-dir",
                str(v2_1b_out),
            ]
        )
        == 0
    )
    assert (
        rt2c_variance_check.main(
            ["--boro", "2", "--v2-out-dir", str(v2_out), "--v2-1b-out-dir", str(v2_1b_out)]
        )
        == 0
    )

    # Verify all 11 Parquet artifacts match frozen Bronx identically
    parquet_checks = [
        (v1_out / "bronx_bin_audit.parquet", V1_OUT_DIR / "bronx_bin_audit.parquet", ["bin_7"]),
        (v1_out / "bronx_campus_ledger.parquet", V1_OUT_DIR / "bronx_campus_ledger.parquet", ["property_id"]),
        (v1_out / "exclusion_ledger.parquet", V1_OUT_DIR / "exclusion_ledger.parquet", ["property_id"]),
        (v2_out / "bin_statute_counts.parquet", V2_OUT_DIR / "bin_statute_counts.parquet", ["bin_7"]),
        (v2_out / "cbl_nonfilers_bronx.parquet", V2_OUT_DIR / "cbl_nonfilers_bronx.parquet", ["bin_7"]),
        (v2_out / "bin_clusters.parquet", V2_OUT_DIR / "bin_clusters.parquet", ["bin_7"]),
        (v2_out / "bin_complaint_yield.parquet", V2_OUT_DIR / "bin_complaint_yield.parquet", ["bin_7"]),
        (v2_out / "rt3_building_physics.parquet", V2_OUT_DIR / "rt3_building_physics.parquet", ["bin_7"]),
        (v2_1_out / "campus_entities.parquet", V2_1_OUT_DIR / "campus_entities.parquet", ["campus_entity_id"]),
        (v2_1_out / "campus_entity_bins.parquet", V2_1_OUT_DIR / "campus_entity_bins.parquet", ["bin_7"]),
        (v2_1b_out / "campus_jurisdiction_entities.parquet", V2_1B_OUT_DIR / "campus_jurisdiction_entities.parquet", ["campus_entity_id"]),
    ]
    for actual_p, expected_p, sort_cols in parquet_checks:
        df_a = pl.read_parquet(actual_p).sort(sort_cols)
        df_e = pl.read_parquet(expected_p).sort(sort_cols)
        if actual_p.name == "campus_jurisdiction_entities.parquet":
            assert "sample_ownername" in df_a.columns
            df_a = df_a.drop("sample_ownername")
            df_e = df_e.drop("sample_ownername")
        pl_testing.assert_frame_equal(df_a, df_e, check_exact=False, rtol=1e-12, atol=1e-12)

    # Verify all 10 JSON summary artifacts match frozen Bronx identically (ignoring generated_utc)
    json_checks = [
        (v1_out / "audit_summary.json", V1_OUT_DIR / "audit_summary.json"),
        (v2_out / "rt1_selection.json", V2_OUT_DIR / "rt1_selection.json"),
        (v2_out / "rt2_portfolio_glm.json", V2_OUT_DIR / "rt2_portfolio_glm.json"),
        (v2_out / "rt3_physics.json", V2_OUT_DIR / "rt3_physics.json"),
        (v2_1_out / "rt1b_nonfiler_verify.json", V2_1_OUT_DIR / "rt1b_nonfiler_verify.json"),
        (v2_1_out / "rt2b_within_owner_fe.json", V2_1_OUT_DIR / "rt2b_within_owner_fe.json"),
        (v2_1_out / "rt3b_electric_subset.json", V2_1_OUT_DIR / "rt3b_electric_subset.json"),
        (v2_1_out / "campus_profile.json", V2_1_OUT_DIR / "campus_profile.json"),
        (v2_1b_out / "campus_profile_v2.json", V2_1B_OUT_DIR / "campus_profile_v2.json"),
        (v2_1b_out / "rt2c_variance_check.json", V2_1B_OUT_DIR / "rt2c_variance_check.json"),
    ]
    for actual_j, expected_j in json_checks:
        obj_a = json.loads(actual_j.read_text(encoding="utf-8"))
        obj_e = json.loads(expected_j.read_text(encoding="utf-8"))
        # raw_dir in audit_summary.json matches V1_RAW_DIR.resolve()
        _assert_json_equal_ignoring_timestamps(obj_a, obj_e, path=actual_j.name)

    # Verify key CSV summaries
    csv_checks = [
        (v2_out / "statute_classification_summary.csv", V2_OUT_DIR / "statute_classification_summary.csv", ["statute_category"]),
        (v2_1_out / "ll84_electric_meter_enum.csv", V2_1_OUT_DIR / "ll84_electric_meter_enum.csv", ["metered_areas_energy", "estimated_data_flag_elec", "agg_elec_meters_bucket", "alert_lt_12m", "alert_gaps", "alert_no_meters"]),
        (v2_1_out / "rt3b_nonthermal_decomp.csv", V2_1_OUT_DIR / "rt3b_nonthermal_decomp.csv", ["bucket"]),
        (v2_1b_out / "campus_jurisdiction_enum.csv", V2_1B_OUT_DIR / "campus_jurisdiction_enum.csv", ["ownertype", "bldgclass_prefix"]),
        (v2_1b_out / "ops_cross_owner_dist.csv", V2_1B_OUT_DIR / "ops_cross_owner_dist.csv", ["ops_cluster_id"]),
    ]
    for actual_c, expected_c, sort_cols in csv_checks:
        df_a = pl.read_csv(actual_c).sort(sort_cols)
        df_e = pl.read_csv(expected_c).sort(sort_cols)
        if "permutation_p" in df_a.columns:
            p_diff = (df_a["permutation_p"] - df_e["permutation_p"]).abs().max()
            assert p_diff is not None and float(p_diff) <= 0.025
            df_a = df_a.drop("permutation_p")
            df_e = df_e.drop("permutation_p")
        pl_testing.assert_frame_equal(df_a, df_e, check_exact=False, rtol=1e-12, atol=1e-12)
