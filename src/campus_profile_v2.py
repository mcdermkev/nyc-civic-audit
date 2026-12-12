"""Campus Jurisdiction Stratification: Public/NYCHA vs Co-op/Condo vs Private Rental (408 deduplicated campuses)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import polars as pl
from scipy.stats import mannwhitneyu

from src.boro import add_boro_argument, get_borough
from src.build_audit import N_PERMUTATIONS, RNG_SEED, _permutation_pvalue_two_sided
from src.receipts import verify_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent

PUBLIC_OWNERNAME_RE = re.compile(
    r"\b(NYC\s+HOUSING\s+AUTHORITY|NYCHA|CITY\s+OF\s+NEW\s+YORK|METROPOLITAN\s+TRANSPORTATION)\b",
    re.IGNORECASE,
)
PACT_RAD_RE = re.compile(r"\b(RAD|PACT)\b", re.IGNORECASE)
COOP_CONDO_CLASSES = {"D4", "D0", "C6", "C8"}


def _eval_top_vs_iqr(sub: pl.DataFrame, label: str) -> dict[str, Any]:
    ev = sub.filter((pl.col("dedup_unitsres") > 0) & pl.col("site_eui_kbtu_ft").is_not_null())
    if ev.height < 10:
        return {
            "stratum": label,
            "n_entities": int(sub.height),
            "n_evaluable": int(ev.height),
            "dedup_unitsres": int(sub["dedup_unitsres"].sum()),
            "dedup_gfa_msqft": float(sub["dedup_gfa_sqft"].sum() / 1e6),
            "open_class_c": int(sub["open_class_c"].sum()),
            "pooled_class_c_per_unit": float(sub["open_class_c"].sum() / sub["dedup_unitsres"].sum())
            if sub["dedup_unitsres"].sum() > 0
            else None,
            "insufficient_n": True,
        }

    p25, p75, p90 = np.percentile(ev["site_eui_kbtu_ft"].to_numpy(), [25, 75, 90])
    top = ev.filter(pl.col("site_eui_kbtu_ft") >= float(p90))
    iqr = ev.filter((pl.col("site_eui_kbtu_ft") >= float(p25)) & (pl.col("site_eui_kbtu_ft") <= float(p75)))
    x = top["open_class_c_per_unit"].to_numpy()
    y = iqr["open_class_c_per_unit"].to_numpy()
    mw = mannwhitneyu(x, y, alternative="two-sided")
    perm_p = _permutation_pvalue_two_sided(x, y, n_perm=N_PERMUTATIONS, seed=RNG_SEED)
    top_mean = float(np.mean(x))
    iqr_mean = float(np.mean(y))
    return {
        "stratum": label,
        "n_entities": int(sub.height),
        "n_evaluable": int(ev.height),
        "dedup_unitsres": int(sub["dedup_unitsres"].sum()),
        "dedup_gfa_msqft": float(sub["dedup_gfa_sqft"].sum() / 1e6),
        "open_class_c": int(sub["open_class_c"].sum()),
        "pooled_class_c_per_unit": float(sub["open_class_c"].sum() / sub["dedup_unitsres"].sum())
        if sub["dedup_unitsres"].sum() > 0
        else None,
        "mean_class_c_per_unit": float(ev["open_class_c_per_unit"].mean()),
        "median_class_c_per_unit": float(ev["open_class_c_per_unit"].median()),
        "p90_eui": float(p90),
        "n_top": int(top.height),
        "n_iqr": int(iqr.height),
        "top_mean_per_unit": top_mean,
        "iqr_mean_per_unit": iqr_mean,
        "top_median_per_unit": float(np.median(x)),
        "iqr_median_per_unit": float(np.median(y)),
        "rate_ratio_mean": float(top_mean / iqr_mean) if iqr_mean > 0 else None,
        "mann_whitney_p": float(mw.pvalue),
        "permutation_p": float(perm_p),
        "insufficient_n": False,
    }


def run_campus_profile_v2(
    *,
    v1_raw_dir: Path,
    v2_raw_dir: Path,
    v2_1_out_dir: Path,
    v2_1b_out_dir: Path,
    boro: int = 2,
) -> dict[str, Any]:
    """Stratify the 408 deduplicated campus entities by jurisdiction and evaluate H3."""
    boro_spec = get_borough(boro)
    verify_manifest(v1_raw_dir / "manifest.json", base_dir=v1_raw_dir)
    verify_manifest(v2_raw_dir / "manifest.json", base_dir=v2_raw_dir)
    verify_manifest(v2_1_out_dir / "manifest.json", base_dir=v2_1_out_dir)
    v2_1b_out_dir.mkdir(parents=True, exist_ok=True)

    ent_path = (v2_1_out_dir / "campus_entities.parquet").resolve().as_posix()
    ebins_path = (v2_1_out_dir / "campus_entity_bins.parquet").resolve().as_posix()
    pluto_path = (v1_raw_dir / boro_spec.pluto_filename).resolve().as_posix()
    cbl_path = (v2_raw_dir / "dob_cbl_2026.parquet").resolve().as_posix()

    con = duckdb.connect(":memory:")
    try:
        # 1. Zero-assumption live enumeration across 408 campus entities
        enum_df = con.execute(
            f"""
            WITH cb AS (
                SELECT campus_entity_id, UNNEST(STRING_SPLIT(member_bbls, ';')) AS bbl_10
                FROM read_parquet('{ent_path}')
                WHERE member_bbls != ''
            ),
            pl AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') AS bbl_10,
                    COALESCE(NULLIF(TRIM(ownertype), ''), '<NULL>') AS ownertype,
                    COALESCE(NULLIF(TRIM(bldgclass), ''), '<NULL>') AS bldgclass
                FROM read_parquet('{pluto_path}')
                QUALIFY ROW_NUMBER() OVER (PARTITION BY REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') ORDER BY bbl) = 1
            )
            SELECT
                pl.ownertype,
                LEFT(pl.bldgclass, 2) AS bldgclass_prefix,
                COUNT(DISTINCT cb.campus_entity_id) AS n_entities,
                COUNT(*) AS n_bbls
            FROM cb LEFT JOIN pl ON cb.bbl_10 = pl.bbl_10
            GROUP BY 1, 2
            ORDER BY n_entities DESC, 1, 2
            """
        ).pl()
        enum_df.write_csv(v2_1b_out_dir / "campus_jurisdiction_enum.csv")

        bbl_attrs = con.execute(
            f"""
            WITH cb AS (
                SELECT campus_entity_id, UNNEST(STRING_SPLIT(member_bbls, ';')) AS bbl_10
                FROM read_parquet('{ent_path}')
                WHERE member_bbls != ''
            ),
            pl AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') AS bbl_10,
                    COALESCE(NULLIF(TRIM(ownertype), ''), '') AS ownertype,
                    COALESCE(NULLIF(TRIM(bldgclass), ''), '') AS bldgclass,
                    COALESCE(NULLIF(TRIM(ownername), ''), '') AS ownername,
                    TRY_CAST(unitsres AS INTEGER) AS bbl_unitsres
                FROM read_parquet('{pluto_path}')
                QUALIFY ROW_NUMBER() OVER (PARTITION BY REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') ORDER BY bbl) = 1
            )
            SELECT cb.campus_entity_id, cb.bbl_10, pl.ownertype, pl.bldgclass, pl.ownername, COALESCE(pl.bbl_unitsres, 0) AS bbl_unitsres
            FROM cb LEFT JOIN pl ON cb.bbl_10 = pl.bbl_10
            """
        ).pl()

        bin_cbl = con.execute(
            f"""
            WITH cbl AS (
                SELECT
                    bin_7,
                    CASE WHEN UPPER(TRIM(COALESCE(ll97_pathway_col_c, ''))) = 'Y'
                              AND TRIM(COALESCE(ll97_pathway_col_d, '')) IN ('0','1','2','3','4')
                         THEN 'CP' || TRIM(ll97_pathway_col_d)
                         ELSE 'NOT_LL97' END AS cbl_pathway
                FROM read_parquet('{cbl_path}')
                WHERE bin_7 LIKE '{boro_spec.bin_like}'
                QUALIFY ROW_NUMBER() OVER (PARTITION BY bin_7 ORDER BY bbl_10 NULLS LAST) = 1
            )
            SELECT eb.campus_entity_id, eb.bin_7, COALESCE(cbl.cbl_pathway, 'NOT_IN_CBL') AS cbl_pathway
            FROM read_parquet('{ebins_path}') eb
            LEFT JOIN cbl ON eb.bin_7 = cbl.bin_7
            """
        ).pl()
    finally:
        con.close()

    entities_df = pl.read_parquet(ent_path)
    bbl_by_ent = bbl_attrs.partition_by("campus_entity_id", as_dict=True)
    bin_by_ent = bin_cbl.partition_by("campus_entity_id", as_dict=True)

    strata_rows: list[dict[str, Any]] = []
    tiebreak_rows: list[dict[str, Any]] = []

    for r in entities_df.iter_rows(named=True):
        eid = r["campus_entity_id"]
        b_df = bbl_by_ent.get((eid,) if (eid,) in bbl_by_ent else eid)
        c_df = bin_by_ent.get((eid,) if (eid,) in bin_by_ent else eid)

        ownertypes = {x for x in b_df["ownertype"].to_list() if x} if b_df is not None else set()
        bldgclasses = [bc.upper() for bc in b_df["bldgclass"].to_list() if bc] if b_df is not None else []
        ownernames = [on for on in b_df["ownername"].to_list() if on] if b_df is not None else []
        pathways = set(c_df["cbl_pathway"].to_list()) if c_df is not None else set()

        has_cp4 = "CP4" in pathways
        has_public_ot = bool(ownertypes & {"C", "M", "O"})
        has_public_name = any(PUBLIC_OWNERNAME_RE.search(on) for on in ownernames)
        is_pact_rad = any(PACT_RAD_RE.search(on) for on in ownernames)
        is_public = has_cp4 or has_public_ot or has_public_name

        n_bc = max(len(bldgclasses), 1)
        coop_condo_cnt = sum(1 for bc in bldgclasses if bc in COOP_CONDO_CLASSES or bc.startswith("R"))
        is_coop_condo = (coop_condo_cnt / n_bc) >= 0.50

        has_x_hdfc = "X" in ownertypes

        raw_flags = []
        if is_public:
            raw_flags.append("public_nycha_city")
        if is_coop_condo:
            raw_flags.append("coop_condo")
        if has_x_hdfc:
            raw_flags.append("tax_exempt_x_hdfc")
        if not raw_flags or (not is_public and not is_coop_condo and not has_x_hdfc):
            raw_flags.append("private_market")

        if is_public:
            primary = "public_nycha_city"
            detailed = "public_nycha_pact_rad" if is_pact_rad else "public_nycha_trad_city"
        elif is_coop_condo:
            primary = "coop_condo"
            detailed = "coop_condo"
        else:
            primary = "private_rental"
            detailed = "private_rental_tax_exempt_x_hdfc" if has_x_hdfc else "private_rental_market"

        if len(raw_flags) > 1:
            tiebreak_rows.append(
                {
                    "campus_entity_id": eid,
                    "assigned_primary": primary,
                    "assigned_detailed": detailed,
                    "candidate_flags": "|".join(raw_flags),
                    "ownertypes": "|".join(sorted(ownertypes)),
                    "pathways": "|".join(sorted(pathways)),
                    "bldgclasses": "|".join(sorted(set(bldgclasses))),
                }
            )

        strata_rows.append(
            {
                "campus_entity_id": eid,
                "jurisdiction_stratum": primary,
                "jurisdiction_detailed": detailed,
                "has_cp4": has_cp4,
                "is_pact_rad": is_pact_rad,
                "has_x_hdfc": has_x_hdfc,
                "sample_ownername": ownernames[0] if ownernames else "",
            }
        )

    pl.DataFrame(tiebreak_rows).write_csv(v2_1b_out_dir / "campus_mixed_lot_tiebreaks.csv")
    strat_df = entities_df.join(pl.DataFrame(strata_rows), on="campus_entity_id", how="left")
    strat_df.write_parquet(v2_1b_out_dir / "campus_jurisdiction_entities.parquet", compression="zstd")

    stratum_results = [
        _eval_top_vs_iqr(strat_df, "all_408_campuses"),
        _eval_top_vs_iqr(strat_df.filter(pl.col("jurisdiction_stratum") == "public_nycha_city"), "public_nycha_city"),
        _eval_top_vs_iqr(strat_df.filter(pl.col("jurisdiction_detailed") == "public_nycha_trad_city"), "public_nycha_trad_excl_rad"),
        _eval_top_vs_iqr(strat_df.filter(pl.col("jurisdiction_stratum") == "coop_condo"), "coop_condo"),
        _eval_top_vs_iqr(strat_df.filter(pl.col("jurisdiction_stratum") == "private_rental"), "private_rental"),
        _eval_top_vs_iqr(strat_df.filter(pl.col("jurisdiction_detailed") == "private_rental_market"), "private_rental_market"),
        _eval_top_vs_iqr(strat_df.filter(pl.col("jurisdiction_detailed") == "private_rental_tax_exempt_x_hdfc"), "private_rental_tax_exempt_x_hdfc"),
    ]

    priv = next(r for r in stratum_results if r["stratum"] == "private_rental")
    h3_stands = bool(
        not priv.get("insufficient_n")
        and (priv.get("rate_ratio_mean") or 1.0) < 1.0
        and (priv.get("mann_whitney_p") or 1.0) < 0.05
    )
    h3_verdict = "H3_STANDS" if h3_stands else "H3_RETRACTED_JURISDICTION_ARTIFACT"

    payload = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "total_campus_entities": int(strat_df.height),
        "mixed_lot_tiebreaks_count": len(tiebreak_rows),
        "h3_verdict": h3_verdict,
        "stratum_results": stratum_results,
    }
    (v2_1b_out_dir / "campus_profile_v2.json").write_text(json.dumps(payload, indent=2, default=float) + "\n", encoding="utf-8")

    md = [
        "# Campus-Tier Jurisdiction Stratification (v2.1b)",
        "",
        f"- **Pre-Registered H3 Verdict:** **`{h3_verdict}`**",
        f"- **Mixed-lot tie-breaks logged:** `{len(tiebreak_rows)}` (priority: `public_nycha_city > coop_condo > private_rental_tax_exempt_x_hdfc > private_rental_market`).",
        "",
        "## 1. Live Enumeration of PLUTO `ownertype` × `bldgclass` Across 408 Campuses (Top 15)",
        "",
        "| `ownertype` | `bldgclass` | Campus Entities | BBLs |",
        "|---|---|---:|---:|",
    ]
    for r in enum_df.head(15).to_dicts():
        md.append(f"| `{r['ownertype']}` | `{r['bldgclass_prefix']}` | {r['n_entities']} | {r['n_bbls']} |")

    md.extend(
        [
            "",
            "## 2. Per-Stratum Campus Profile & Top-Decile EUI vs. IQR Comparison",
            "",
            "| Stratum | Entities (Eval) | Units | Dedup GFA (M) | Open Class C | Pooled / Unit | Top Mean | IQR Mean | Rate Ratio | MW p | Perm p (10k) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in stratum_results:
        if r.get("insufficient_n"):
            md.append(
                f"| `{r['stratum']}` | {r['n_entities']} ({r['n_evaluable']}) | {r['dedup_unitsres']:,} | {r['dedup_gfa_msqft']:.2f} | "
                f"{r['open_class_c']:,} | {r['pooled_class_c_per_unit']:.4f} | insufficient N | — | — | — | — |"
            )
        else:
            rr = f"{r['rate_ratio_mean']:.2f}x" if r["rate_ratio_mean"] is not None else "N/A"
            md.append(
                f"| `{r['stratum']}` | {r['n_entities']} ({r['n_evaluable']}) | {r['dedup_unitsres']:,} | {r['dedup_gfa_msqft']:.2f} | "
                f"{r['open_class_c']:,} | {r['pooled_class_c_per_unit']:.4f} | {r['top_mean_per_unit']:.4f} | {r['iqr_mean_per_unit']:.4f} | "
                f"{rr} | {r['mann_whitney_p']:.4g} | {r['permutation_p']:.4g} |"
            )

    (v2_1b_out_dir / "campus_profile_v2.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[OK] Wrote campus_profile_v2 outputs to {v2_1b_out_dir} (verdict={h3_verdict})")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Campus Jurisdiction Stratification (v2.1b).")
    add_boro_argument(parser)
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v2-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2-2026-12-11")
    parser.add_argument("--v2-1-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2_1")
    parser.add_argument("--v2-1b-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2_1b")
    args = parser.parse_args(argv)
    run_campus_profile_v2(
        v1_raw_dir=args.v1_raw_dir.resolve(),
        v2_raw_dir=args.v2_raw_dir.resolve(),
        v2_1_out_dir=args.v2_1_out_dir.resolve(),
        v2_1b_out_dir=args.v2_1b_out_dir.resolve(),
        boro=args.boro,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
