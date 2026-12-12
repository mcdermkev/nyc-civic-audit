"""v2.1b Manifest Finalizer: verify upstream manifests, write V2_1B_CLOSING_CHECKS_REPORT.md, sign v2_1b/manifest.json."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
from pathlib import Path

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


def finalize_v2_1b(
    *,
    v1_raw_dir: Path,
    v1_out_dir: Path,
    v2_raw_dir: Path,
    v2_out_dir: Path,
    v2_1_raw_dir: Path,
    v2_1_out_dir: Path,
    v2_1b_out_dir: Path,
) -> Path:
    """Verify v1/v2/v2.1 manifests, write closing checks synthesis, and sign data/out/v2_1b/manifest.json."""
    for m_path, b_dir in (
        (v1_raw_dir / "manifest.json", v1_raw_dir),
        (v1_out_dir / "manifest.json", v1_out_dir),
        (v2_raw_dir / "manifest.json", v2_raw_dir),
        (v2_out_dir / "manifest.json", v2_out_dir),
        (v2_1_raw_dir / "manifest.json", v2_1_raw_dir),
        (v2_1_out_dir / "manifest.json", v2_1_out_dir),
    ):
        verify_manifest(m_path, base_dir=b_dir)

    camp2 = json.loads((v2_1b_out_dir / "campus_profile_v2.json").read_text(encoding="utf-8"))
    rt2c = json.loads((v2_1b_out_dir / "rt2c_variance_check.json").read_text(encoding="utf-8"))

    git_commit = _git_output(["rev-parse", "HEAD"])
    git_branch = _git_output(["rev-parse", "--abbrev-ref", "HEAD"])
    v1_tag = _git_output(["rev-parse", "v1-bronx-anchor^{commit}"])
    v2_tag = _git_output(["rev-parse", "v2-red-team-anchor^{commit}"])

    by_strat = {r["stratum"]: r for r in camp2["stratum_results"]}
    pub = by_strat["public_nycha_city"]
    coop = by_strat["coop_condo"]
    priv = by_strat["private_rental"]
    owner312 = next(v for v in rt2c["variance_decompositions"] if v["cohort"] == "owner_312_identifying_cont")
    ops74 = rt2c["ops_cross_owner_74_summary"]

    lines = [
        "# NYC Civic Audit — v2.1b Closing Checks Report",
        "",
        f"- **Generated UTC:** `{dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')}`",
        f"- **Git Branch / Commit:** `{git_branch}` @ `{git_commit}` (v1: `{v1_tag}`, v2: `{v2_tag}`)",
        "",
        "## 1. Campus Jurisdiction Stratification (H3 Evaluation)",
        "",
        f"- **Pre-registered H3 Verdict:** **`{camp2['h3_verdict']}`**",
        f"- **`public_nycha_city` (`n={pub['n_entities']}`):** {pub['dedup_unitsres']:,} units, {pub['open_class_c']:,} open Class C (pooled = **{pub['pooled_class_c_per_unit']:.4f}**/unit).",
        f"- **`coop_condo` (`n={coop['n_entities']}`):** {coop['dedup_unitsres']:,} units, {coop['open_class_c']:,} open Class C (pooled = **{coop['pooled_class_c_per_unit']:.4f}**/unit), top vs IQR RR = **{coop.get('rate_ratio_mean', float('nan')):.2f}x** (MW `p = {coop.get('mann_whitney_p', float('nan')):.4g}`).",
        f"- **`private_rental` (`n={priv['n_entities']}`):** {priv['dedup_unitsres']:,} units, {priv['open_class_c']:,} open Class C (pooled = **{priv['pooled_class_c_per_unit']:.4f}**/unit), top vs IQR RR = **{priv.get('rate_ratio_mean', float('nan')):.2f}x** (MW `p = {priv.get('mann_whitney_p', float('nan')):.4g}`, perm `p = {priv.get('permutation_p', float('nan')):.4g}`).",
        "",
        "## 2. Within-Owner Variance & Ops Cross-Owner Sanity",
        "",
        f"- **`312` identifying `pre-1940` owner portfolios (`{owner312['n_buildings']:,}` buildings):** `between_sd = {owner312['between_sd']:.4f}`, `within_sd = {owner312['within_sd']:.4f}`, **ICC = {owner312['icc']:.3f}** (**{owner312['within_variance_share']:.1%}** within-portfolio variance share).",
        f"- **`74` identifying `pre-1940` ops portfolios:** **{ops74['n_spanning_ge_2_owners']} / {ops74['n_identifying_ops_portfolios']} ({ops74['share_spanning_ge_2_owners']:.1%})** span `>= 2` distinct `owner_cluster_id`s (median = {ops74['median_owners_per_ops']:.1f}, max = {ops74['max_owners_per_ops']}).",
    ]
    (v2_1b_out_dir / "V2_1B_CLOSING_CHECKS_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    entries = [
        make_entry(p, v2_1b_out_dir, source="v2_1b_closing_checks")
        for p in sorted(v2_1b_out_dir.iterdir(), key=lambda x: x.name)
        if p.is_file() and p.name != "manifest.json"
    ]
    out_manifest = v2_1b_out_dir / "manifest.json"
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
    verify_manifest(out_manifest, base_dir=v2_1b_out_dir)
    print(f"[OK] Signed {len(entries)} v2.1b artifacts in {out_manifest}")
    return out_manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Finalize v2.1b manifest and closing checks report.")
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v1-out-dir", type=Path, default=REPO_ROOT / "data" / "out")
    parser.add_argument("--v2-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2-2026-12-11")
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    parser.add_argument("--v2-1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2_1-2026-12-11")
    parser.add_argument("--v2-1-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2_1")
    parser.add_argument("--v2-1b-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2_1b")
    args = parser.parse_args(argv)
    finalize_v2_1b(
        v1_raw_dir=args.v1_raw_dir.resolve(),
        v1_out_dir=args.v1_out_dir.resolve(),
        v2_raw_dir=args.v2_raw_dir.resolve(),
        v2_out_dir=args.v2_out_dir.resolve(),
        v2_1_raw_dir=args.v2_1_raw_dir.resolve(),
        v2_1_out_dir=args.v2_1_out_dir.resolve(),
        v2_1b_out_dir=args.v2_1b_out_dir.resolve(),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
