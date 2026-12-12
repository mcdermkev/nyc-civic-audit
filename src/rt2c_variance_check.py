"""RT-2c Within-Owner Variance Decomposition & Ops Cross-Owner Sanity Check."""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from src.boro import add_boro_argument, get_borough
from src.receipts import verify_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent


def anova_variance_decomposition(values: np.ndarray, groups: np.ndarray, label: str) -> dict[str, Any]:
    """Unbalanced one-way random-effects ANOVA decomposition of between- vs within-cluster variance."""
    order = np.argsort(groups, kind="mergesort")
    y = values[order]
    g = groups[order]
    _, starts, counts = np.unique(g, return_index=True, return_counts=True)

    G = len(counts)
    N = len(y)
    grand_mean = float(np.mean(y))
    g_means = np.add.reduceat(y, starts) / counts
    g_idx = np.repeat(np.arange(G), counts)

    ss_within = float(np.sum((y - g_means[g_idx]) ** 2))
    ss_between = float(np.sum(counts * (g_means - grand_mean) ** 2))
    ms_within = ss_within / (N - G)
    ms_between = ss_between / (G - 1)
    n0 = (N - float(np.sum(counts**2)) / N) / (G - 1)
    sigma2_between = max(0.0, (ms_between - ms_within) / n0)
    sigma2_within = ms_within
    total_var = sigma2_between + sigma2_within
    icc = sigma2_between / total_var if total_var > 0 else 0.0

    # Within-group thermal ranges
    g_ranges = []
    for st, cnt in zip(starts, counts):
        blk = y[st : st + cnt]
        g_ranges.append(float(np.max(blk) - np.min(blk)))

    return {
        "cohort": label,
        "n_portfolios": int(G),
        "n_buildings": int(N),
        "mean_log_thermal_eui": grand_mean,
        "between_var": float(sigma2_between),
        "within_var": float(sigma2_within),
        "between_sd": float(np.sqrt(sigma2_between)),
        "within_sd": float(np.sqrt(sigma2_within)),
        "icc": float(icc),
        "within_variance_share": float(1.0 - icc),
        "median_within_portfolio_log_range": float(np.median(g_ranges)),
        "p75_within_portfolio_log_range": float(np.percentile(g_ranges, 75)),
    }


def run_rt2c_variance_check(
    *,
    v2_out_dir: Path,
    v2_1b_out_dir: Path,
    boro: int = 2,
) -> dict[str, Any]:
    """Compute log(thermal_eui) variance decomposition and ops cross-owner distribution."""
    get_borough(boro)
    verify_manifest(v2_out_dir / "manifest.json", base_dir=v2_out_dir)
    v2_1b_out_dir.mkdir(parents=True, exist_ok=True)

    pre = pl.read_parquet(v2_out_dir / "rt3_building_physics.parquet").filter(
        (pl.col("era") == "pre-1940")
        & pl.col("thermal_eui_2024").is_not_null()
        & (pl.col("thermal_eui_2024") > 0)
    )
    p90_therm = float(np.percentile(pre["thermal_eui_2024"].to_numpy(), 90))
    pre = pre.with_columns(
        pl.col("thermal_eui_2024").log().alias("log_thermal_eui"),
        (pl.col("thermal_eui_2024") >= p90_therm).cast(pl.Int64).alias("top_decile_thermal"),
    )

    # Identifying subsets matching RT-2b exactly
    owner_cont_ids = set(
        pre.group_by("owner_cluster_id")
        .agg(
            pl.len().alias("n"),
            pl.col("log_thermal_eui").std(ddof=0).alias("sd"),
            pl.col("open_class_c").sum().alias("yc"),
        )
        .filter((pl.col("n") >= 2) & (pl.col("sd") > 1e-9) & (pl.col("yc") > 0))["owner_cluster_id"]
        .to_list()
    )
    owner_bin_ids = set(
        pre.group_by("owner_cluster_id")
        .agg(
            pl.col("top_decile_thermal").min().alias("mn"),
            pl.col("top_decile_thermal").max().alias("mx"),
            pl.col("open_class_c").sum().alias("yc"),
        )
        .filter((pl.col("mn") < pl.col("mx")) & (pl.col("yc") > 0))["owner_cluster_id"]
        .to_list()
    )
    ops_cont_ids = set(
        pre.group_by("ops_cluster_id")
        .agg(
            pl.len().alias("n"),
            pl.col("log_thermal_eui").std(ddof=0).alias("sd"),
            pl.col("open_class_c").sum().alias("yc"),
        )
        .filter((pl.col("n") >= 2) & (pl.col("sd") > 1e-9) & (pl.col("yc") > 0))["ops_cluster_id"]
        .to_list()
    )
    ops_bin_ids = set(
        pre.group_by("ops_cluster_id")
        .agg(
            pl.col("top_decile_thermal").min().alias("mn"),
            pl.col("top_decile_thermal").max().alias("mx"),
            pl.col("open_class_c").sum().alias("yc"),
        )
        .filter((pl.col("mn") < pl.col("mx")) & (pl.col("yc") > 0))["ops_cluster_id"]
        .to_list()
    )

    var_decomps = []
    for lbl, sub_df, gcol in (
        ("owner_312_identifying_cont", pre.filter(pl.col("owner_cluster_id").is_in(list(owner_cont_ids))), "owner_cluster_id"),
        ("owner_105_identifying_bin", pre.filter(pl.col("owner_cluster_id").is_in(list(owner_bin_ids))), "owner_cluster_id"),
        ("ops_254_identifying_cont", pre.filter(pl.col("ops_cluster_id").is_in(list(ops_cont_ids))), "ops_cluster_id"),
        ("ops_74_identifying_bin", pre.filter(pl.col("ops_cluster_id").is_in(list(ops_bin_ids))), "ops_cluster_id"),
    ):
        var_decomps.append(
            anova_variance_decomposition(
                sub_df["log_thermal_eui"].to_numpy(),
                sub_df[gcol].to_numpy(),
                lbl,
            )
        )

    # Ops cross-owner distribution among the 74 identifying ops portfolios
    ops_74_df = pre.filter(pl.col("ops_cluster_id").is_in(list(ops_bin_ids)))
    ops_cross_rows: list[dict[str, Any]] = []
    for ops_id, grp in ops_74_df.group_by("ops_cluster_id", maintain_order=True):
        oid = ops_id[0] if isinstance(ops_id, tuple) else ops_id
        top_owners = set(grp.filter(pl.col("top_decile_thermal") == 1)["owner_cluster_id"].to_list())
        nontop_owners = set(grp.filter(pl.col("top_decile_thermal") == 0)["owner_cluster_id"].to_list())
        all_owners = top_owners | nontop_owners
        ops_cross_rows.append(
            {
                "ops_cluster_id": oid,
                "n_buildings": int(grp.height),
                "n_top_decile_buildings": int(grp.filter(pl.col("top_decile_thermal") == 1).height),
                "n_distinct_owner_clusters": len(all_owners),
                "n_owners_top_decile": len(top_owners),
                "n_owners_non_top": len(nontop_owners),
                "spans_ge_2_owners": len(all_owners) >= 2,
                "has_cross_owner_contrast": (top_owners != nontop_owners),
                "total_open_class_c": int(grp["open_class_c"].sum()),
            }
        )

    ops_dist_df = pl.DataFrame(ops_cross_rows).sort("n_distinct_owner_clusters", descending=True)
    ops_dist_df.write_csv(v2_1b_out_dir / "ops_cross_owner_dist.csv")

    owners_per_ops = ops_dist_df["n_distinct_owner_clusters"].to_numpy()
    ops_summary = {
        "n_identifying_ops_portfolios": int(ops_dist_df.height),
        "n_spanning_ge_2_owners": int(ops_dist_df.filter(pl.col("spans_ge_2_owners")).height),
        "share_spanning_ge_2_owners": float(ops_dist_df["spans_ge_2_owners"].mean()),
        "n_with_cross_owner_contrast": int(ops_dist_df.filter(pl.col("has_cross_owner_contrast")).height),
        "share_with_cross_owner_contrast": float(ops_dist_df["has_cross_owner_contrast"].mean()),
        "median_owners_per_ops": float(np.median(owners_per_ops)),
        "mean_owners_per_ops": float(np.mean(owners_per_ops)),
        "p75_owners_per_ops": float(np.percentile(owners_per_ops, 75)),
        "p90_owners_per_ops": float(np.percentile(owners_per_ops, 90)),
        "max_owners_per_ops": int(np.max(owners_per_ops)),
    }

    payload = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "variance_decompositions": var_decomps,
        "ops_cross_owner_74_summary": ops_summary,
    }
    (v2_1b_out_dir / "rt2c_variance_check.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    md = [
        "# RT-2c Within-Owner Variance Decomposition & Ops Cross-Owner Check",
        "",
        "## 1. Variance Decomposition of `log(thermal_eui)` (`pre-1940` Identifying Portfolios)",
        "",
        "| Cohort | Portfolios (G) | Buildings (N) | Between SD | Within SD | ICC | Within-Portfolio Var Share | Median Within Log-Range |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for v in var_decomps:
        md.append(
            f"| `{v['cohort']}` | {v['n_portfolios']} | {v['n_buildings']:,} | {v['between_sd']:.4f} | "
            f"{v['within_sd']:.4f} | {v['icc']:.3f} | {v['within_variance_share']:.1%} | {v['median_within_portfolio_log_range']:.3f} |"
        )

    md.extend(
        [
            "",
            "## 2. Distinct `owner_cluster_id`s per `ops_cluster_id` (74 Identifying Pre-1940 Ops Portfolios)",
            "",
            f"- Ops portfolios spanning `>= 2` distinct owner clusters: **{ops_summary['n_spanning_ge_2_owners']} / {ops_summary['n_identifying_ops_portfolios']} ({ops_summary['share_spanning_ge_2_owners']:.1%})**",
            f"- Ops portfolios with cross-owner contrast between top-decile and non-top buildings: **{ops_summary['n_with_cross_owner_contrast']} / {ops_summary['n_identifying_ops_portfolios']} ({ops_summary['share_with_cross_owner_contrast']:.1%})**",
            f"- Distinct owners per ops portfolio: median = **{ops_summary['median_owners_per_ops']:.1f}**, mean = **{ops_summary['mean_owners_per_ops']:.2f}**, P75 = **{ops_summary['p75_owners_per_ops']:.1f}**, P90 = **{ops_summary['p90_owners_per_ops']:.1f}**, max = **{ops_summary['max_owners_per_ops']}**.",
        ]
    )
    (v2_1b_out_dir / "rt2c_variance_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[OK] Wrote RT-2c variance & ops cross-owner outputs to {v2_1b_out_dir}")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RT-2c Within-Owner Variance & Ops Cross-Owner Check.")
    add_boro_argument(parser)
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    parser.add_argument("--v2-1b-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2_1b")
    args = parser.parse_args(argv)
    run_rt2c_variance_check(v2_out_dir=args.v2_out_dir.resolve(), v2_1b_out_dir=args.v2_1b_out_dir.resolve(), boro=args.boro)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
