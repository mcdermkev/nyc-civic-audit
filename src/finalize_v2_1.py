"""v2.1 Manifest Finalizer: verify upstream manifests, synthesize V2_1_MICRO_AUDITS_REPORT.md, sign v2_1/manifest.json."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
from pathlib import Path
from typing import Any

from src.receipts import make_entry, sha256_file, verify_manifest, write_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = REPO_ROOT / "EXPERIMENT_SPEC.md"
PROTOCOL_PATH = REPO_ROOT / "RED_TEAM_PROTOCOL.md"


def _git_output(args: list[str]) -> str:
    try:
        proc = subprocess.run(["git", *args], cwd=str(REPO_ROOT), capture_output=True, text=True, check=True)
        return proc.stdout.strip()
    except Exception:
        return "UNKNOWN"


def finalize_v2_1(
    *,
    v1_raw_dir: Path,
    v1_out_dir: Path,
    v2_raw_dir: Path,
    v2_out_dir: Path,
    v2_1_raw_dir: Path,
    v2_1_out_dir: Path,
) -> Path:
    """Verify v1/v2/v2.1 manifests, write V2_1_MICRO_AUDITS_REPORT.md, and sign data/out/v2_1/manifest.json."""
    for m_path, b_dir in (
        (v1_raw_dir / "manifest.json", v1_raw_dir),
        (v1_out_dir / "manifest.json", v1_out_dir),
        (v2_raw_dir / "manifest.json", v2_raw_dir),
        (v2_out_dir / "manifest.json", v2_out_dir),
        (v2_1_raw_dir / "manifest.json", v2_1_raw_dir),
    ):
        verify_manifest(m_path, base_dir=b_dir)

    rt2b = json.loads((v2_1_out_dir / "rt2b_within_owner_fe.json").read_text(encoding="utf-8"))
    rt1b = json.loads((v2_1_out_dir / "rt1b_nonfiler_verify.json").read_text(encoding="utf-8"))
    rt3b = json.loads((v2_1_out_dir / "rt3b_electric_subset.json").read_text(encoding="utf-8"))
    camp = json.loads((v2_1_out_dir / "campus_profile.json").read_text(encoding="utf-8"))

    git_commit = _git_output(["rev-parse", "HEAD"])
    git_branch = _git_output(["rev-parse", "--abbrev-ref", "HEAD"])
    v1_tag = _git_output(["rev-parse", "v1-bronx-anchor^{commit}"])
    v2_tag = _git_output(["rev-parse", "v2-red-team-anchor^{commit}"])

    spec_map = {s["spec_name"]: s for s in rt2b["specs"]}
    ow_bin = spec_map["pre1940_owner_binary_stock_fullctrl"]["fe_qml"]
    ow_cont = spec_map["pre1940_owner_logtherm_stock_fullctrl"]["fe_qml"]
    ow_prosp = spec_map["pre1940_owner_binary_prosp_fullctrl"]["fe_qml"]
    delinq = rt1b["pre1940_178_verification"]["truly_delinquent_vs_iqr"]
    elec_strict = next(c for c in rt3b["electric_subset_comparisons"] if c["subset"] == "whole_bldg_elec_strict")

    lines = [
        "# NYC Civic Audit — v2.1 Micro-Audits Synthesis Report",
        "",
        f"- **Generated UTC:** `{dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')}`",
        f"- **Git Branch / Commit:** `{git_branch}` @ `{git_commit}` (v1: `{v1_tag}`, v2: `{v2_tag}`)",
        "",
        "## 1. RT-2b Within-Owner Conditional Poisson FE (Wooldridge 1999 QML)",
        "",
        f"- **Binary `top_decile_thermal_eui` (`pre-1940` stock):** `{ow_bin['n_identifying_portfolios']}` portfolios / `{ow_bin['n_identifying_buildings']}` buildings / `{ow_bin['total_events']:,}` events -> **IRR = {ow_bin['irr']:.3f}** (QML 95% CI `{ow_bin['ci95_low_qml']:.3f}–{ow_bin['ci95_high_qml']:.3f}`, `p = {ow_bin['p_qml']:.4g}`, 1k boot `{ow_bin['boot_ci95_low']:.3f}–{ow_bin['boot_ci95_high']:.3f}`).",
        f"- **Binary `top_decile_thermal_eui` (`pre-1940` CY2025–26 incidence):** `{ow_prosp['n_identifying_portfolios']}` portfolios -> **IRR = {ow_prosp['irr']:.3f}** (QML `p = {ow_prosp['p_qml']:.4g}`, boot `{ow_prosp['boot_ci95_low']:.3f}–{ow_prosp['boot_ci95_high']:.3f}`).",
        f"- **Continuous `log(thermal_eui)` (`pre-1940` stock):** `{ow_cont['n_identifying_portfolios']}` portfolios / `{ow_cont['n_identifying_buildings']}` buildings -> **IRR per +1 log unit = {ow_cont['irr']:.3f}** (QML `p = {ow_cont['p_qml']:.4g}`, boot `{ow_cont['boot_ci95_low']:.3f}–{ow_cont['boot_ci95_high']:.3f}`).",
        "",
        "## 2. RT-1b Non-Filer Delinquency Verification",
        "",
        f"- **Reconciliation:** `{rt1b['reconciliation']['single_bldg_mf_3plus']}` (single-bldg MF) + `{rt1b['reconciliation']['campus_multibldg']}` (campus) + `{rt1b['reconciliation']['other_non_mf_non_campus']}` (other) = `{rt1b['reconciliation']['total_cbl_ll84_nonfilers']:,}`.",
        f"- **`pre-1940` `truly_delinquent` ONLY (`n={delinq['group_a']['n']}`):** mean = **{delinq['group_a']['mean']:.4f}** open Class C/unit vs IQR filers `0.3924` (**RR = {delinq['rate_ratio_mean']:.2f}x**, MW `p = {delinq['mann_whitney_p']:.4g}`).",
        "",
        "## 3. RT-3b Electric Metering Subset & Non-Thermal Decomposition",
        "",
        f"- **Verified whole-building electricity (`whole_bldg_elec_strict`, `n_pre1940={elec_strict['n_pre1940']}`):** `pre-1940` electric RR = **{elec_strict['pre1940']['rate_ratio_mean']:.2f}x** (MW `p = {elec_strict['pre1940']['mann_whitney_p']:.4g}`).",
        "",
        "## 4. Campus-Tier Profile (Zero Double-Counting)",
        "",
        f"- **{camp['raw_campus_ledger_rows']:,} raw rows -> {camp['dedup_entities_count']:,} unique campus entities ({camp['dedup_distinct_bins']:,} BINs):** deduplicated GFA = **{camp['dedup_gfa_sqft']/1e6:.2f}M sq ft**, units = **{camp['dedup_unitsres_total']:,}**, BIN-summed open Class C = **{camp['total_open_class_c']:,}** (pooled = **{camp['pooled_open_class_c_per_unit']:.4f}**/unit).",
        f"- Campus top-decile EUI vs IQR peers: **RR = {camp['campus_top_decile_vs_iqr']['rate_ratio_mean']:.2f}x** (MW `p = {camp['campus_top_decile_vs_iqr']['mann_whitney_p']:.4g}`).",
    ]
    (v2_1_out_dir / "V2_1_MICRO_AUDITS_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    entries = [
        make_entry(p, v2_1_out_dir, source="v2_1_micro_audits")
        for p in sorted(v2_1_out_dir.iterdir(), key=lambda x: x.name)
        if p.is_file() and p.name != "manifest.json"
    ]
    out_manifest = v2_1_out_dir / "manifest.json"
    write_manifest(
        out_manifest,
        entries,
        run_metadata={
            "git_commit": git_commit,
            "git_branch": git_branch,
            "v1_tag_commit": v1_tag,
            "v2_tag_commit": v2_tag,
            "v1_raw_manifest_sha256": sha256_file(v1_raw_dir / "manifest.json"),
            "v2_raw_manifest_sha256": sha256_file(v2_raw_dir / "manifest.json"),
            "v2_1_raw_manifest_sha256": sha256_file(v2_1_raw_dir / "manifest.json"),
            "red_team_protocol_sha256": sha256_file(PROTOCOL_PATH) if PROTOCOL_PATH.is_file() else None,
        },
        spec_path=SPEC_PATH if SPEC_PATH.is_file() else None,
    )
    verify_manifest(out_manifest, base_dir=v2_1_out_dir)
    print(f"[OK] Signed {len(entries)} v2.1 artifacts in {out_manifest}")
    return out_manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Finalize v2.1 manifest and synthesis report.")
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v1-out-dir", type=Path, default=REPO_ROOT / "data" / "out")
    parser.add_argument("--v2-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2-2026-12-11")
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    parser.add_argument("--v2-1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2_1-2026-12-11")
    parser.add_argument("--v2-1-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2_1")
    args = parser.parse_args(argv)
    finalize_v2_1(
        v1_raw_dir=args.v1_raw_dir.resolve(),
        v1_out_dir=args.v1_out_dir.resolve(),
        v2_raw_dir=args.v2_raw_dir.resolve(),
        v2_out_dir=args.v2_out_dir.resolve(),
        v2_1_raw_dir=args.v2_1_raw_dir.resolve(),
        v2_1_out_dir=args.v2_1_out_dir.resolve(),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
