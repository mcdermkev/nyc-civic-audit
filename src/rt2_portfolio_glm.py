"""RT-2 LLC Portfolio Clustering & Negative Binomial GLM with Cluster-Robust SEs & 1,000-Draw Bootstrap."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import polars as pl
import statsmodels.api as sm

from src.boro import add_boro_argument, get_borough
from src.receipts import verify_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent
RNG_SEED = 42
N_BOOTSTRAP = 1000

PO_BOX_RE = re.compile(r"\bP\.?\s*O\.?\s*BOX\b", re.IGNORECASE)
REG_AGENT_RE = re.compile(
    r"\b(C\s*T\s*CORP|CORPORATION\s+SERVICE|CSC\b|REGISTERED\s+AGENT|NATIONAL\s+REGISTERED|"
    r"LAW\s+OFFICE|ATTORNEY|ESQ\b|LLP\b|P\.?C\.?\b)\b",
    re.IGNORECASE,
)
GENERIC_NAMES = {"", "NONE", "N/A", "NA", "UNKNOWN", "OWNER", "AGENT", "MANAGER", "MANAGING AGENT", "SELF"}


def _norm_name(raw: str | None) -> str:
    if not raw:
        return ""
    s = re.sub(r"[^A-Z0-9\s]", " ", raw.upper())
    s = re.sub(r"\bLIMITED LIABILITY COMPANY\b", "LLC", s)
    s = re.sub(r"\bINCORPORATED\b", "INC", s)
    s = re.sub(r"\bCORPORATION\b", "CORP", s)
    s = re.sub(r"\bMANAGEMENT\b", "MGMT", s)
    s = re.sub(r"\s+", " ", s).strip()
    return "" if s in GENERIC_NAMES else s


def _norm_addr(house: str | None, street: str | None, zipcode: str | None) -> str:
    h = re.sub(r"[^A-Z0-9\s]", "", (house or "").upper()).strip()
    st = re.sub(r"[^A-Z0-9\s]", " ", (street or "").upper())
    st = re.sub(r"\bSTREET\b", "ST", st)
    st = re.sub(r"\bAVENUE\b", "AVE", st)
    st = re.sub(r"\bBOULEVARD\b", "BLVD", st)
    st = re.sub(r"\bROAD\b", "RD", st)
    st = re.sub(r"\bPLACE\b", "PL", st)
    st = re.sub(r"\bPARKWAY\b", "PKWY", st)
    st = re.sub(r"\s+", " ", st).strip()
    z = re.sub(r"[^0-9]", "", (zipcode or ""))[:5]
    if not h and not st:
        return ""
    return f"{h} {st} {z}".strip()


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        if x not in self.parent:
            self.parent[x] = x
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def _build_clusters(
    contacts_df: pl.DataFrame,
    audit_bins: list[str],
    bin_to_reg: dict[str, str],
    role_types: tuple[str, ...],
    prefix: str,
    blacklisted_addrs: set[str],
    ambiguous_log: list[dict[str, Any]],
) -> dict[str, str]:
    """Build deterministic connected-component clusters over normalized names + non-blacklisted addresses."""
    sub = contacts_df.filter(pl.col("type").is_in(list(role_types)))
    reg_to_entities: dict[str, set[str]] = defaultdict(set)
    reg_to_addrs: dict[str, set[str]] = defaultdict(set)

    for r in sub.iter_rows(named=True):
        reg_id = r["registrationid"]
        corp = _norm_name(r["corporationname"])
        person = _norm_name(f"{r['firstname'] or ''} {r['lastname'] or ''}")
        addr = r["norm_addr"] or ""

        if corp:
            reg_to_entities[reg_id].add(f"N:{corp}")
        elif person:
            reg_to_entities[reg_id].add(f"P:{person}")

        if addr and addr not in blacklisted_addrs:
            reg_to_addrs[reg_id].add(f"A:{addr}")

    uf = _UnionFind()
    for reg_id, ents in reg_to_entities.items():
        addrs = reg_to_addrs.get(reg_id, set())
        # Quarantine overly broad multi-entity links (>4 distinct entities on one registration)
        if len(ents) > 4:
            ambiguous_log.append(
                {
                    "cluster_type": prefix,
                    "registrationid": reg_id,
                    "n_entities": len(ents),
                    "reason": "gt_4_distinct_entities_on_registration",
                }
            )
            uf.find(f"REG:{reg_id}")
            continue

        tokens = sorted(ents | addrs)
        if not tokens:
            uf.find(f"REG:{reg_id}")
        else:
            anchor = tokens[0]
            uf.union(f"REG:{reg_id}", anchor)
            for t in tokens[1:]:
                uf.union(anchor, t)

    out: dict[str, str] = {}
    for b7 in audit_bins:
        reg_id = bin_to_reg.get(b7)
        if not reg_id:
            out[b7] = f"unreg_{prefix}_{b7}"
        else:
            root = uf.find(f"REG:{reg_id}")
            out[b7] = f"{prefix}_{abs(hash(root)) % 10**10:010d}" if False else f"{prefix}_{root}"
    return out


def _effective_clusters(groups: np.ndarray) -> dict[str, Any]:
    _, counts = np.unique(groups, return_counts=True)
    n = float(np.sum(counts))
    g_star = (n * n) / float(np.sum(counts * counts))
    return {
        "n_clusters": int(len(counts)),
        "effective_clusters_g_star": float(g_star),
        "max_cluster_size": int(np.max(counts)),
        "median_cluster_size": float(np.median(counts)),
    }


def _fit_nb_glm_with_se(
    df_pd: pd.DataFrame,
    include_era: bool,
    n_boot: int = N_BOOTSTRAP,
) -> dict[str, Any]:
    """Fit Poisson (dispersion check) + NB2 GLM with standard, owner-clustered, ops-clustered SEs & bootstrap."""
    y = df_pd["open_class_c"].to_numpy(dtype=float)
    offset = np.log(df_pd["pluto_unitsres"].to_numpy(dtype=float))

    cat_cols = ["nta", "unit_band", "cbl_pathway"]
    if include_era:
        cat_cols = ["era"] + cat_cols

    dummies = pd.get_dummies(df_pd[cat_cols], drop_first=True, dtype=float)
    X_df = pd.concat(
        [
            pd.Series(1.0, index=df_pd.index, name="const"),
            df_pd["top_decile_eui"].astype(float),
            dummies,
        ],
        axis=1,
    )
    # Drop zero-variance columns (except const)
    keep_cols = ["const"] + [c for c in X_df.columns if c != "const" and X_df[c].std() > 0]
    X_df = X_df[keep_cols]
    X = X_df.to_numpy(dtype=float)
    top_idx = keep_cols.index("top_decile_eui")

    # 1. Poisson dispersion check
    pois_res = sm.GLM(y, X, family=sm.families.Poisson(), offset=offset).fit(maxiter=100)
    pois_disp = float(pois_res.pearson_chi2 / pois_res.df_resid)

    # 2. Estimate NB2 alpha via auxiliary OLS on Poisson residuals (Cameron & Trivedi 1990)
    mu = np.clip(pois_res.mu, 1e-6, None)
    aux_y = ((y - mu) ** 2 - y) / mu
    alpha_raw = float(np.sum(aux_y * mu) / np.sum(mu * mu))
    alpha_hat = max(0.05, min(alpha_raw, 20.0))

    nb_family = sm.families.NegativeBinomial(alpha=alpha_hat)
    nb_std = sm.GLM(y, X, family=nb_family, offset=offset).fit(maxiter=100)

    owner_groups = df_pd["owner_cluster_id"].to_numpy()
    ops_groups = df_pd["ops_cluster_id"].to_numpy()

    nb_owner = sm.GLM(y, X, family=nb_family, offset=offset).fit(
        cov_type="cluster", cov_kwds={"groups": owner_groups}, maxiter=100
    )
    nb_ops = sm.GLM(y, X, family=nb_family, offset=offset).fit(
        cov_type="cluster", cov_kwds={"groups": ops_groups}, maxiter=100
    )

    def _extract(res_obj: Any) -> dict[str, Any]:
        beta = float(res_obj.params[top_idx])
        se = float(res_obj.bse[top_idx])
        pval = float(res_obj.pvalues[top_idx])
        return {
            "beta": beta,
            "se": se,
            "irr": float(np.exp(beta)),
            "ci95_low": float(np.exp(beta - 1.96 * se)),
            "ci95_high": float(np.exp(beta + 1.96 * se)),
            "p_value": pval,
        }

    # 3. 1,000-draw cluster bootstrap (owner_cluster_id and ops_cluster_id)
    def _cluster_bootstrap(groups_arr: np.ndarray) -> dict[str, Any]:
        rng = np.random.default_rng(RNG_SEED)
        uniq_g = np.unique(groups_arr)
        g_to_idx = {g: np.where(groups_arr == g)[0] for g in uniq_g}
        n_g = len(uniq_g)
        irrs: list[float] = []
        for _ in range(n_boot):
            sampled_g = rng.choice(uniq_g, size=n_g, replace=True)
            row_idx = np.concatenate([g_to_idx[g] for g in sampled_g])
            X_b = X[row_idx]
            y_b = y[row_idx]
            off_b = offset[row_idx]
            # Keep const + top_decile_eui + non-constant covariates
            var_ok = np.std(X_b, axis=0) > 0
            var_ok[0] = True
            var_ok[top_idx] = True
            if np.std(X_b[:, top_idx]) == 0:
                continue
            X_sub = X_b[:, var_ok]
            top_sub_idx = int(np.sum(var_ok[:top_idx]))
            try:
                fit_b = sm.GLM(y_b, X_sub, family=nb_family, offset=off_b).fit(maxiter=40)
                if fit_b.converged:
                    irrs.append(float(np.exp(fit_b.params[top_sub_idx])))
            except Exception:
                continue
        arr = np.array(irrs)
        return {
            "n_draws_requested": n_boot,
            "n_draws_converged": int(len(arr)),
            "irr_median": float(np.median(arr)),
            "irr_ci95_low": float(np.percentile(arr, 2.5)),
            "irr_ci95_high": float(np.percentile(arr, 97.5)),
        }

    return {
        "n_buildings": int(len(df_pd)),
        "poisson_pearson_dispersion": pois_disp,
        "nb2_alpha_hat": alpha_hat,
        "converged": bool(nb_std.converged),
        "owner_cluster_stats": _effective_clusters(owner_groups),
        "ops_cluster_stats": _effective_clusters(ops_groups),
        "standard_se": _extract(nb_std),
        "owner_clustered_se": _extract(nb_owner),
        "ops_clustered_se": _extract(nb_ops),
        "owner_cluster_bootstrap_1000": _cluster_bootstrap(owner_groups),
        "ops_cluster_bootstrap_1000": _cluster_bootstrap(ops_groups),
    }


def run_rt2_portfolio_glm(
    *,
    v1_raw_dir: Path,
    v1_out_dir: Path,
    v2_raw_dir: Path,
    v2_out_dir: Path,
    boro: int = 2,
) -> dict[str, Any]:
    """Execute RT-2 entity resolution, address blacklisting, and cluster-robust NB GLM."""
    boro_spec = get_borough(boro)
    verify_manifest(v1_raw_dir / "manifest.json", base_dir=v1_raw_dir)
    verify_manifest(v1_out_dir / "manifest.json", base_dir=v1_out_dir)
    verify_manifest(v2_raw_dir / "manifest.json", base_dir=v2_raw_dir)
    v2_out_dir.mkdir(parents=True, exist_ok=True)

    audit_path = (v1_out_dir / boro_spec.audit_filename).resolve().as_posix()
    ll84_path = (v1_raw_dir / boro_spec.ll84_filename).resolve().as_posix()
    hpd_path = (v1_raw_dir / boro_spec.hpd_filename).resolve().as_posix()
    reg_path = (v2_raw_dir / boro_spec.reg_filename).resolve().as_posix()
    contacts_path = (v2_raw_dir / "hpd_contacts.parquet").resolve().as_posix()
    cbl_path = (v2_raw_dir / "dob_cbl_2026.parquet").resolve().as_posix()

    con = duckdb.connect(":memory:")
    try:
        # 1. Latest registration per BIN
        regs_df = con.execute(
            f"""
            SELECT
                REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                TRIM(registrationid) AS registrationid,
                TRIM(buildingid) AS buildingid
            FROM read_parquet('{reg_path}')
            WHERE REGEXP_MATCHES(REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g'), '{boro_spec.bin_regex}')
            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g')
                ORDER BY TRY_CAST(lastregistrationdate AS DATE) DESC NULLS LAST, TRY_CAST(registrationid AS BIGINT) DESC NULLS LAST
            ) = 1
            """
        ).pl()

        reg_ids_sql = f"SELECT DISTINCT registrationid FROM ({'SELECT TRIM(registrationid) AS registrationid FROM read_parquet(' + repr(reg_path) + ')'})"
        contacts_df = con.execute(
            f"""
            SELECT
                TRIM(registrationid) AS registrationid,
                TRIM(COALESCE(type, '')) AS type,
                TRIM(COALESCE(corporationname, '')) AS corporationname,
                TRIM(COALESCE(firstname, '')) AS firstname,
                TRIM(COALESCE(lastname, '')) AS lastname,
                TRIM(COALESCE(businesshousenumber, '')) AS businesshousenumber,
                TRIM(COALESCE(businessstreetname, '')) AS businessstreetname,
                TRIM(COALESCE(businesszip, '')) AS businesszip
            FROM read_parquet('{contacts_path}')
            WHERE TRIM(registrationid) IN (SELECT DISTINCT TRIM(registrationid) FROM read_parquet('{reg_path}'))
            """
        ).pl()

        # 2. Audit table + NTA + CBL pathway
        base_df = con.execute(
            f"""
            WITH ll84_nta AS (
                SELECT TRIM(property_id) AS property_id, NULLIF(NULLIF(TRIM(nta2020), ''), 'Not Available') AS ll84_nta
                FROM read_parquet('{ll84_path}')
                WHERE TRY_CAST(report_year AS INTEGER) = 2024
                QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(property_id) ORDER BY report_submission_date DESC NULLS LAST) = 1
            ),
            hpd_nta AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                    MODE(NULLIF(TRIM(nta), '')) AS hpd_nta
                FROM read_parquet('{hpd_path}')
                GROUP BY 1
            ),
            cbl_pw AS (
                SELECT
                    bin_7,
                    CASE
                        WHEN UPPER(TRIM(COALESCE(ll97_pathway_col_c, ''))) = 'Y'
                             AND TRIM(COALESCE(ll97_pathway_col_d, '')) IN ('0','1','2','3','4')
                        THEN 'CP' || TRIM(ll97_pathway_col_d)
                        ELSE 'NOT_IN_LL97_CBL'
                    END AS cbl_pathway
                FROM read_parquet('{cbl_path}')
                WHERE bin_7 LIKE '{boro_spec.bin_like}'
                QUALIFY ROW_NUMBER() OVER (PARTITION BY bin_7 ORDER BY bbl_10 NULLS LAST) = 1
            )
            SELECT
                a.property_id,
                a.report_year,
                a.bin_7,
                a.bbl_10,
                a.era,
                a.pluto_unitsres,
                a.site_eui_kbtu_ft,
                a.open_class_c,
                a.open_class_c_per_unit,
                COALESCE(ln.ll84_nta, hn.hpd_nta, 'UNKNOWN') AS raw_nta,
                CASE
                    WHEN a.pluto_unitsres < 20 THEN '01_1_to_19'
                    WHEN a.pluto_unitsres < 50 THEN '02_20_to_49'
                    WHEN a.pluto_unitsres < 100 THEN '03_50_to_99'
                    ELSE '04_100_plus'
                END AS unit_band,
                COALESCE(cp.cbl_pathway, 'NOT_IN_LL97_CBL') AS cbl_pathway
            FROM read_parquet('{audit_path}') a
            LEFT JOIN ll84_nta ln ON a.property_id = ln.property_id
            LEFT JOIN hpd_nta hn ON a.bin_7 = hn.bin_7
            LEFT JOIN cbl_pw cp ON a.bin_7 = cp.bin_7
            """
        ).pl()
    finally:
        con.close()

    # Normalize contact addresses & detect blacklist
    norm_addrs = [
        _norm_addr(h, s, z)
        for h, s, z in zip(
            contacts_df["businesshousenumber"].to_list(),
            contacts_df["businessstreetname"].to_list(),
            contacts_df["businesszip"].to_list(),
        )
    ]
    norm_entities = [
        _norm_name(c) or _norm_name(f"{fn or ''} {ln or ''}")
        for c, fn, ln in zip(
            contacts_df["corporationname"].to_list(),
            contacts_df["firstname"].to_list(),
            contacts_df["lastname"].to_list(),
        )
    ]
    contacts_norm = contacts_df.with_columns(
        pl.Series("norm_addr", norm_addrs),
        pl.Series("norm_entity", norm_entities),
    )

    addr_stats = (
        contacts_norm.filter(pl.col("norm_addr") != "")
        .group_by("norm_addr")
        .agg(
            pl.col("registrationid").n_unique().alias("reg_degree"),
            pl.col("norm_entity").filter(pl.col("norm_entity") != "").n_unique().alias("entity_degree"),
        )
    )
    blacklisted_rows: list[dict[str, Any]] = []
    blacklisted_addrs: set[str] = set()
    for r in addr_stats.iter_rows(named=True):
        addr = r["norm_addr"]
        reasons: list[str] = []
        if PO_BOX_RE.search(addr):
            reasons.append("po_box")
        if REG_AGENT_RE.search(addr):
            reasons.append("registered_agent_or_law_firm_kw")
        if int(r["entity_degree"]) >= 15:
            reasons.append("high_degree_ge_15_entities")
        if reasons:
            blacklisted_addrs.add(addr)
            blacklisted_rows.append(
                {
                    "norm_addr": addr,
                    "reg_degree": int(r["reg_degree"]),
                    "entity_degree": int(r["entity_degree"]),
                    "reasons": "|".join(reasons),
                }
            )
    pl.DataFrame(blacklisted_rows).sort("entity_degree", descending=True).write_csv(
        v2_out_dir / "blacklisted_addresses.csv"
    )

    bin_to_reg = dict(zip(regs_df["bin_7"].to_list(), regs_df["registrationid"].to_list()))
    audit_bins = base_df["bin_7"].to_list()
    ambiguous_log: list[dict[str, Any]] = []

    owner_map = _build_clusters(
        contacts_norm,
        audit_bins,
        bin_to_reg,
        ("HeadOfficer", "CorporateOwner", "IndividualOwner"),
        "owner",
        blacklisted_addrs,
        ambiguous_log,
    )
    ops_map = _build_clusters(
        contacts_norm,
        audit_bins,
        bin_to_reg,
        ("Agent", "SiteManager"),
        "ops",
        blacklisted_addrs,
        ambiguous_log,
    )
    if ambiguous_log:
        pl.DataFrame(ambiguous_log).write_csv(v2_out_dir / "ambiguous_cluster_links.csv")
    else:
        pl.DataFrame(schema={"cluster_type": pl.Utf8, "registrationid": pl.Utf8, "n_entities": pl.Int64, "reason": pl.Utf8}).write_csv(
            v2_out_dir / "ambiguous_cluster_links.csv"
        )

    # Collapse small NTAs (< 15 buildings)
    nta_counts = base_df.group_by("raw_nta").agg(pl.len().alias("n"))
    small_ntas = set(nta_counts.filter(pl.col("n") < 15)["raw_nta"].to_list())

    p90_eui = float(np.percentile(base_df["site_eui_kbtu_ft"].to_numpy(), 90))
    clusters_df = base_df.with_columns(
        pl.Series("registrationid", [bin_to_reg.get(b) for b in audit_bins]),
        pl.Series("owner_cluster_id", [owner_map[b] for b in audit_bins]),
        pl.Series("ops_cluster_id", [ops_map[b] for b in audit_bins]),
        pl.when(pl.col("raw_nta").is_in(list(small_ntas)))
        .then(pl.lit("OTHER_SMALL_NTA"))
        .otherwise(pl.col("raw_nta"))
        .alias("nta"),
        (pl.col("site_eui_kbtu_ft") >= p90_eui).cast(pl.Int64).alias("top_decile_eui"),
    )
    clusters_df.write_parquet(v2_out_dir / "bin_clusters.parquet", compression="zstd")

    df_pd = clusters_df.to_pandas()
    pooled_res = _fit_nb_glm_with_se(df_pd, include_era=True, n_boot=N_BOOTSTRAP)

    df_pre = df_pd[df_pd["era"] == "pre-1940"].copy()
    p90_pre = float(np.percentile(df_pre["site_eui_kbtu_ft"].to_numpy(), 90))
    df_pre["top_decile_eui"] = (df_pre["site_eui_kbtu_ft"] >= p90_pre).astype(int)
    pre1940_res = _fit_nb_glm_with_se(df_pre, include_era=False, n_boot=N_BOOTSTRAP)

    top_owner_clusters = (
        clusters_df.group_by("owner_cluster_id")
        .agg(
            pl.len().alias("n_buildings"),
            pl.col("open_class_c").sum().alias("total_open_class_c"),
            pl.col("top_decile_eui").sum().alias("n_top_decile_eui"),
        )
        .sort("n_buildings", descending=True)
        .head(10)
        .to_dicts()
    )

    payload = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "entity_resolution": {
            "audit_buildings": int(clusters_df.height),
            "registered_hpd_buildings": int(clusters_df.filter(pl.col("registrationid").is_not_null()).height),
            "blacklisted_addresses_count": len(blacklisted_rows),
            "ambiguous_links_quarantined": len(ambiguous_log),
            "top_10_owner_clusters": top_owner_clusters,
        },
        "pooled_nb_glm": pooled_res,
        "pre1940_nb_glm": pre1940_res,
    }
    (v2_out_dir / "rt2_portfolio_glm.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    md = [
        "# RT-2 Portfolio Clustering & Negative Binomial GLM Report",
        "",
        "## 1. Entity Resolution & Blacklist Summary",
        "",
        f"- Audit buildings: **{clusters_df.height:,}** (HPD-registered: **{payload['entity_resolution']['registered_hpd_buildings']:,}**)",
        f"- Blacklisted high-degree / PO-Box / registered-agent addresses: **{len(blacklisted_rows):,}**",
        f"- Ambiguous multi-entity registrations quarantined: **{len(ambiguous_log):,}**",
        "",
        "## 2. Negative Binomial GLM (`open_class_c ~ top_decile_eui + era + nta + unit_band + cbl_pathway`, `offset=log(unitsres)`)",
        "",
        "| Model | N | Poisson Disp | NB2 alpha | Owner Clusters (G / G*) | Ops Clusters (G / G*) | IRR (95% CI) Std | Owner-Cluster p | Ops-Cluster p | Owner Boot 95% CI (1k) |",
        "|---|---:|---:|---:|---|---|---|---:|---:|---|",
    ]
    for label, res in (("Pooled (all eras)", pooled_res), ("pre-1940 only", pre1940_res)):
        oc = res["owner_cluster_stats"]
        op = res["ops_cluster_stats"]
        std = res["standard_se"]
        ow = res["owner_clustered_se"]
        ops = res["ops_clustered_se"]
        bt = res["owner_cluster_bootstrap_1000"]
        md.append(
            f"| **{label}** | {res['n_buildings']:,} | {res['poisson_pearson_dispersion']:.2f} | "
            f"{res['nb2_alpha_hat']:.3f} | {oc['n_clusters']} / {oc['effective_clusters_g_star']:.1f} | "
            f"{op['n_clusters']} / {op['effective_clusters_g_star']:.1f} | "
            f"{std['irr']:.3f} ({std['ci95_low']:.3f}–{std['ci95_high']:.3f}) | "
            f"{ow['p_value']:.4g} | {ops['p_value']:.4g} | "
            f"{bt['irr_ci95_low']:.3f}–{bt['irr_ci95_high']:.3f} |"
        )

    (v2_out_dir / "rt2_portfolio_glm.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[OK] Wrote RT-2 portfolio GLM outputs to {v2_out_dir}")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RT-2 Portfolio Clustering & Negative Binomial GLM.")
    add_boro_argument(parser)
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v1-out-dir", type=Path, default=REPO_ROOT / "data" / "out")
    parser.add_argument("--v2-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2-2026-12-11")
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    args = parser.parse_args(argv)
    run_rt2_portfolio_glm(
        v1_raw_dir=args.v1_raw_dir.resolve(),
        v1_out_dir=args.v1_out_dir.resolve(),
        v2_raw_dir=args.v2_raw_dir.resolve(),
        v2_out_dir=args.v2_out_dir.resolve(),
        boro=args.boro,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
