"""RT-2b Within-Owner & Within-Ops Conditional Poisson Fixed Effects (Wooldridge 1999 QML)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import statsmodels.api as sm
from scipy.stats import norm

from src.boro import add_boro_argument, get_borough
from src.receipts import verify_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent
RNG_SEED = 42
N_BOOTSTRAP = 1000


def _prune_rank_deficient_cols(
    X: np.ndarray,
    group_slices: list[slice],
    col_names: list[str],
) -> tuple[np.ndarray, list[str]]:
    """Drop covariate columns with zero within-group variance or linear dependence (keep col 0 = exposure)."""
    if X.shape[1] <= 1:
        return X, col_names

    # Demean within group to check within-group variation
    X_dm = np.empty_like(X, dtype=float)
    for sl in group_slices:
        blk = X[sl]
        X_dm[sl] = blk - np.mean(blk, axis=0, keepdims=True)

    keep = [0]
    for j in range(1, X.shape[1]):
        if np.std(X_dm[:, j]) <= 1e-10:
            continue
        cand = X_dm[:, keep + [j]]
        if np.linalg.matrix_rank(cand) == len(keep) + 1:
            keep.append(j)
    return X[:, keep], [col_names[k] for k in keep]


def fit_conditional_poisson_fe(
    *,
    y: np.ndarray,
    exposure: np.ndarray,
    X: np.ndarray,
    groups: np.ndarray,
    col_names: list[str],
    require_binary_variation: bool = False,
    n_boot: int = N_BOOTSTRAP,
    seed: int = RNG_SEED,
    max_iter: int = 80,
) -> dict[str, Any]:
    """Exact Wooldridge (1999) Conditional Poisson FE QML with cluster-robust sandwich SE & bootstrap."""
    y = np.asarray(y, dtype=float)
    exposure = np.asarray(exposure, dtype=float)
    X = np.asarray(X, dtype=float)
    groups = np.asarray(groups)

    # Sort by group so each group is a contiguous slice
    order = np.argsort(groups, kind="mergesort")
    y_s = y[order]
    exp_s = exposure[order]
    X_s = X[order]
    g_s = groups[order]

    uniq_g, start_idx, counts = np.unique(g_s, return_index=True, return_counts=True)

    valid_indices: list[int] = []
    for g_idx, (st, cnt) in enumerate(zip(start_idx, counts)):
        if cnt < 2:
            continue
        sl = slice(st, st + cnt)
        if np.sum(y_s[sl]) <= 0:
            continue
        x0 = X_s[sl, 0]
        if require_binary_variation:
            if np.min(x0) >= np.max(x0):
                continue
        else:
            if np.std(x0) <= 1e-9:
                continue
        valid_indices.append(g_idx)

    if len(valid_indices) < 3:
        return {"insufficient_groups": True, "n_groups": len(valid_indices)}

    sel_mask = np.zeros(len(y_s), dtype=bool)
    for g_idx in valid_indices:
        st, cnt = start_idx[g_idx], counts[g_idx]
        sel_mask[st : st + cnt] = True

    y_f = y_s[sel_mask]
    exp_f = exp_s[sel_mask]
    X_f = X_s[sel_mask]
    g_f = g_s[sel_mask]

    uniq_f, st_f, cnt_f = np.unique(g_f, return_index=True, return_counts=True)
    group_slices = [slice(int(st), int(st + cnt)) for st, cnt in zip(st_f, cnt_f)]

    X_f, kept_names = _prune_rank_deficient_cols(X_f, group_slices, col_names)
    log_exp_f = np.log(exp_f)

    def _solve_newton(
        y_arr: np.ndarray,
        log_e_arr: np.ndarray,
        X_arr: np.ndarray,
        slices: list[slice],
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, bool]:
        p_dim = X_arr.shape[1]
        beta = np.zeros(p_dim, dtype=float)
        starts = np.array([sl.start for sl in slices], dtype=np.intp)
        counts_arr = np.array([sl.stop - sl.start for sl in slices], dtype=np.intp)
        g_idx = np.repeat(np.arange(len(slices), dtype=np.intp), counts_arr)
        Y_g = np.add.reduceat(y_arr, starts)

        def _eval(b: np.ndarray) -> tuple[float, np.ndarray, np.ndarray, np.ndarray]:
            eta = log_e_arr + X_arr @ b
            m_g = np.maximum.reduceat(eta, starts)
            w_g = np.exp(eta - m_g[g_idx])
            sum_w = np.add.reduceat(w_g, starts)
            p_g = w_g / sum_w[g_idx]
            ll = float(np.sum(y_arr * np.log(np.clip(p_g, 1e-300, None))))
            resid = y_arr - Y_g[g_idx] * p_g
            scores = np.add.reduceat(resid[:, None] * X_arr, starts, axis=0)
            x_bar = np.add.reduceat(p_g[:, None] * X_arr, starts, axis=0)
            hess = (X_arr.T @ ((Y_g[g_idx] * p_g)[:, None] * X_arr)) - (x_bar.T @ (Y_g[:, None] * x_bar))
            return ll, scores, hess, np.sum(scores, axis=0)

        converged = False
        ll_cur, scores_cur, hess_cur, grad_cur = _eval(beta)
        for _ in range(max_iter):
            if np.max(np.abs(grad_cur)) < 1e-10:
                converged = True
                break
            try:
                step = np.linalg.solve(hess_cur + 1e-10 * np.eye(p_dim), grad_cur)
            except np.linalg.LinAlgError:
                break
            alpha_ls = 1.0
            accepted = False
            while alpha_ls >= 1e-6:
                beta_try = beta + alpha_ls * step
                ll_try, scores_try, hess_try, grad_try = _eval(beta_try)
                if np.isfinite(ll_try) and ll_try >= ll_cur - 1e-12:
                    beta = beta_try
                    ll_cur, scores_cur, hess_cur, grad_cur = ll_try, scores_try, hess_try, grad_try
                    accepted = True
                    break
                alpha_ls *= 0.5
            if not accepted:
                break
            if np.max(np.abs(step)) < 1e-10:
                converged = True
                break
        return beta, scores_cur, hess_cur, converged

    beta_hat, scores_hat, hess_hat, converged = _solve_newton(y_f, log_exp_f, X_f, group_slices)
    G = len(group_slices)
    meat = scores_hat.T @ scores_hat
    h_inv = np.linalg.inv(hess_hat + 1e-10 * np.eye(X_f.shape[1]))
    cov_qml = (G / max(G - 1, 1)) * (h_inv @ meat @ h_inv)

    b0 = float(beta_hat[0])
    se0 = float(np.sqrt(max(cov_qml[0, 0], 0.0)))
    z0 = b0 / se0 if se0 > 0 else 0.0
    p0 = float(2.0 * (1.0 - norm.cdf(abs(z0))))

    # 1,000-draw portfolio-cluster bootstrap
    rng = np.random.default_rng(seed)
    boot_betas: list[float] = []
    for _ in range(n_boot):
        sampled = rng.integers(0, G, size=G)
        y_b = np.concatenate([y_f[group_slices[i]] for i in sampled])
        le_b = np.concatenate([log_exp_f[group_slices[i]] for i in sampled])
        X_b = np.vstack([X_f[group_slices[i]] for i in sampled])
        slices_b: list[slice] = []
        pos = 0
        for i in sampled:
            sz = group_slices[i].stop - group_slices[i].start
            slices_b.append(slice(pos, pos + sz))
            pos += sz
        X_b_pruned, _ = _prune_rank_deficient_cols(X_b, slices_b, kept_names)
        if np.std(X_b_pruned[:, 0]) <= 1e-10:
            continue
        b_b, _, _, conv_b = _solve_newton(y_b, le_b, X_b_pruned, slices_b)
        if conv_b and np.isfinite(b_b[0]) and abs(b_b[0]) < 10.0:
            boot_betas.append(float(b_b[0]))

    boot_arr = np.exp(np.array(boot_betas)) if boot_betas else np.array([np.nan])
    return {
        "insufficient_groups": False,
        "converged": bool(converged),
        "n_identifying_portfolios": int(G),
        "n_identifying_buildings": int(len(y_f)),
        "total_events": int(np.sum(y_f)),
        "n_controls_kept": int(X_f.shape[1] - 1),
        "beta": b0,
        "se_qml": se0,
        "irr": float(np.exp(b0)),
        "ci95_low_qml": float(np.exp(b0 - 1.96 * se0)),
        "ci95_high_qml": float(np.exp(b0 + 1.96 * se0)),
        "p_qml": p0,
        "boot_n_converged": int(len(boot_betas)),
        "boot_irr_median": float(np.median(boot_arr)),
        "boot_ci95_low": float(np.percentile(boot_arr, 2.5)),
        "boot_ci95_high": float(np.percentile(boot_arr, 97.5)),
    }


def _fit_pooled_poisson_qml(
    df_pd: pd.DataFrame,
    outcome_col: str,
    exposure_col: str,
    group_col: str,
    control_cols: list[str],
) -> dict[str, Any]:
    dummies = pd.get_dummies(df_pd[control_cols], drop_first=True, dtype=float)
    X_df = pd.concat(
        [pd.Series(1.0, index=df_pd.index, name="const"), df_pd[exposure_col].astype(float), dummies],
        axis=1,
    )
    keep = ["const"] + [c for c in X_df.columns if c != "const" and X_df[c].std() > 0]
    X_df = X_df[keep]
    res = sm.GLM(
        df_pd[outcome_col].to_numpy(dtype=float),
        X_df.to_numpy(dtype=float),
        family=sm.families.Poisson(),
        offset=np.log(df_pd["pluto_unitsres"].to_numpy(dtype=float)),
    ).fit(cov_type="cluster", cov_kwds={"groups": df_pd[group_col].to_numpy()}, maxiter=100)
    idx = keep.index(exposure_col)
    b = float(res.params[idx])
    se = float(res.bse[idx])
    return {
        "n_buildings": int(len(df_pd)),
        "n_portfolios": int(df_pd[group_col].nunique()),
        "total_events": int(df_pd[outcome_col].sum()),
        "beta": b,
        "se_qml": se,
        "irr": float(np.exp(b)),
        "ci95_low": float(np.exp(b - 1.96 * se)),
        "ci95_high": float(np.exp(b + 1.96 * se)),
        "p_qml": float(res.pvalues[idx]),
    }


def run_rt2b_within_owner_fe(
    *,
    v2_out_dir: Path,
    v2_1_out_dir: Path,
    boro: int = 2,
) -> dict[str, Any]:
    """Run within-owner and within-ops Conditional Poisson FE QML across pre-1940 & all-eras."""
    get_borough(boro)
    verify_manifest(v2_out_dir / "manifest.json", base_dir=v2_out_dir)
    v2_1_out_dir.mkdir(parents=True, exist_ok=True)

    df = pl.read_parquet(v2_out_dir / "rt3_building_physics.parquet").filter(
        pl.col("thermal_eui_2024").is_not_null() & (pl.col("thermal_eui_2024") > 0)
    )
    pre_df = df.filter(pl.col("era") == "pre-1940")
    p90_pre = float(np.percentile(pre_df["thermal_eui_2024"].to_numpy(), 90))
    p25_pre, p75_pre = np.percentile(pre_df["thermal_eui_2024"].to_numpy(), [25, 75])
    iqr_to_p90_log_jump = float(np.log(p90_pre) - np.log(np.median(pre_df["thermal_eui_2024"].to_numpy())))

    pre_pd = pre_df.with_columns(
        (pl.col("thermal_eui_2024") >= p90_pre).cast(pl.Float64).alias("top_decile_thermal"),
        pl.col("thermal_eui_2024").log().alias("log_thermal_eui"),
    ).to_pandas()

    p90_all = float(np.percentile(df["thermal_eui_2024"].to_numpy(), 90))
    all_pd = df.with_columns(
        (pl.col("thermal_eui_2024") >= p90_all).cast(pl.Float64).alias("top_decile_thermal"),
        pl.col("thermal_eui_2024").log().alias("log_thermal_eui"),
    ).to_pandas()

    specs: list[dict[str, Any]] = []
    portfolio_rows: list[dict[str, Any]] = []

    def _run_fe_pair(
        sub_pd: pd.DataFrame,
        spec_name: str,
        exposure_col: str,
        outcome_col: str,
        group_col: str,
        control_cols: list[str],
        is_binary: bool,
    ) -> dict[str, Any]:
        dummies = pd.get_dummies(sub_pd[control_cols], drop_first=True, dtype=float)
        X_df = pd.concat([sub_pd[exposure_col].astype(float), dummies], axis=1)
        fe_res = fit_conditional_poisson_fe(
            y=sub_pd[outcome_col].to_numpy(dtype=float),
            exposure=sub_pd["pluto_unitsres"].to_numpy(dtype=float),
            X=X_df.to_numpy(dtype=float),
            groups=sub_pd[group_col].to_numpy(),
            col_names=list(X_df.columns),
            require_binary_variation=is_binary,
            n_boot=N_BOOTSTRAP,
            seed=RNG_SEED,
        )
        pooled_full = _fit_pooled_poisson_qml(sub_pd, outcome_col, exposure_col, group_col, control_cols)

        # Also pooled on exact identifying subset for apples-to-apples comparison
        if not fe_res.get("insufficient_groups"):
            grp_stats = sub_pd.groupby(group_col).agg(
                cnt=(exposure_col, "count"),
                mn=(exposure_col, "min"),
                mx=(exposure_col, "max"),
                sd=(exposure_col, "std"),
                ysum=(outcome_col, "sum"),
            )
            if is_binary:
                id_g = grp_stats[(grp_stats["cnt"] >= 2) & (grp_stats["ysum"] > 0) & (grp_stats["mn"] < grp_stats["mx"])].index
            else:
                id_g = grp_stats[(grp_stats["cnt"] >= 2) & (grp_stats["ysum"] > 0) & (grp_stats["sd"] > 1e-9)].index
            pooled_id = _fit_pooled_poisson_qml(
                sub_pd[sub_pd[group_col].isin(id_g)].copy(),
                outcome_col,
                exposure_col,
                group_col,
                control_cols,
            )
            if not is_binary:
                fe_res["implied_irr_median_to_p90"] = float(np.exp(fe_res["beta"] * iqr_to_p90_log_jump))
        else:
            pooled_id = {}

        entry = {
            "spec_name": spec_name,
            "exposure": exposure_col,
            "outcome": outcome_col,
            "group_col": group_col,
            "controls": control_cols,
            "fe_qml": fe_res,
            "pooled_identifying_sample": pooled_id,
            "pooled_full_sample": pooled_full,
        }
        specs.append(entry)
        portfolio_rows.append(
            {
                "spec_name": spec_name,
                "group_col": group_col,
                "outcome": outcome_col,
                "identifying_portfolios": fe_res.get("n_identifying_portfolios"),
                "identifying_buildings": fe_res.get("n_identifying_buildings"),
                "total_events": fe_res.get("total_events"),
                "fe_irr": fe_res.get("irr"),
                "fe_ci95_low_qml": fe_res.get("ci95_low_qml"),
                "fe_ci95_high_qml": fe_res.get("ci95_high_qml"),
                "fe_p_qml": fe_res.get("p_qml"),
                "fe_boot_ci95_low": fe_res.get("boot_ci95_low"),
                "fe_boot_ci95_high": fe_res.get("boot_ci95_high"),
                "pooled_full_irr": pooled_full.get("irr"),
                "pooled_full_p_qml": pooled_full.get("p_qml"),
            }
        )
        return entry

    # Pre-1940 binary & continuous models (Owner + Ops, Stock + Prospective)
    for gcol, glbl in (("owner_cluster_id", "owner"), ("ops_cluster_id", "ops")):
        for outcol, outlbl in (("open_class_c", "stock"), ("prospective_2025_2026_class_c", "prosp")):
            _run_fe_pair(pre_pd, f"pre1940_{glbl}_binary_{outlbl}_fullctrl", "top_decile_thermal", outcol, gcol, ["unit_band", "nta"], True)
            _run_fe_pair(pre_pd, f"pre1940_{glbl}_binary_{outlbl}_unitonly", "top_decile_thermal", outcol, gcol, ["unit_band"], True)
            _run_fe_pair(pre_pd, f"pre1940_{glbl}_logtherm_{outlbl}_fullctrl", "log_thermal_eui", outcol, gcol, ["unit_band", "nta"], False)

    # All-eras check (Owner binary + log thermal on stock)
    _run_fe_pair(all_pd, "all_eras_owner_binary_stock", "top_decile_thermal", "open_class_c", "owner_cluster_id", ["era", "unit_band", "nta"], True)
    _run_fe_pair(all_pd, "all_eras_owner_logtherm_stock", "log_thermal_eui", "open_class_c", "owner_cluster_id", ["era", "unit_band", "nta"], False)

    pl.DataFrame(portfolio_rows).write_csv(v2_1_out_dir / "rt2b_identifying_portfolios.csv")

    payload = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "estimator": "Wooldridge (1999) Conditional Poisson FE QML with portfolio-clustered sandwich SE & 1000-draw bootstrap",
        "pre1940_thermal_p90_kbtu_ft": p90_pre,
        "pre1940_median_to_p90_log_jump": iqr_to_p90_log_jump,
        "specs": specs,
    }
    (v2_1_out_dir / "rt2b_within_owner_fe.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    md = [
        "# RT-2b Within-Owner & Within-Ops Conditional Poisson Fixed Effects (Wooldridge 1999 QML)",
        "",
        f"- **Estimator:** Exact Conditional Poisson FE QML (never FE Negative Binomial; never naive MLE SEs) with portfolio-clustered sandwich SEs and 1,000-draw cluster bootstrap (`seed=42`).",
        f"- **Pre-1940 `thermal_eui` P90 cutoff:** **{p90_pre:.2f} kBtu/ft²** (median-to-P90 log jump = `{iqr_to_p90_log_jump:.3f}`).",
        "",
        "| Spec | Portfolios (G) | Buildings | Events | FE IRR (QML 95% CI) | QML p | Boot 95% CI (1k) | Pooled IRR (p) |",
        "|---|---:|---:|---:|---|---:|---|---|",
    ]
    for r in portfolio_rows:
        md.append(
            f"| `{r['spec_name']}` | {r['identifying_portfolios']} | {r['identifying_buildings']} | {r['total_events']:,} | "
            f"**{r['fe_irr']:.3f}** ({r['fe_ci95_low_qml']:.3f}–{r['fe_ci95_high_qml']:.3f}) | {r['fe_p_qml']:.4g} | "
            f"{r['fe_boot_ci95_low']:.3f}–{r['fe_boot_ci95_high']:.3f} | {r['pooled_full_irr']:.3f} ({r['pooled_full_p_qml']:.4g}) |"
        )
    (v2_1_out_dir / "rt2b_within_owner_fe.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[OK] Wrote RT-2b Conditional Poisson FE QML outputs to {v2_1_out_dir}")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RT-2b Within-Owner Conditional Poisson FE QML.")
    add_boro_argument(parser)
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    parser.add_argument("--v2-1-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2_1")
    args = parser.parse_args(argv)
    run_rt2b_within_owner_fe(v2_out_dir=args.v2_out_dir.resolve(), v2_1_out_dir=args.v2_1_out_dir.resolve(), boro=args.boro)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
