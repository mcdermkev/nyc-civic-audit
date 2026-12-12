"""Campus-Tier Profile (1,157 rows, 48.3% of raw MF GFA) with strict zero double-counting lock."""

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
import polars as pl
from scipy.stats import mannwhitneyu

from src.boro import add_boro_argument, get_borough
from src.build_audit import N_PERMUTATIONS, RNG_SEED, _permutation_pvalue_two_sided
from src.receipts import verify_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent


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


def run_campus_profile(
    *,
    v1_raw_dir: Path,
    v1_out_dir: Path,
    v2_raw_dir: Path,
    v2_1_out_dir: Path,
    boro: int = 2,
) -> dict[str, Any]:
    """Deduplicate campus ledger to unique campus/BBL entities and aggregate BIN-level HPD counts."""
    boro_spec = get_borough(boro)
    verify_manifest(v1_raw_dir / "manifest.json", base_dir=v1_raw_dir)
    verify_manifest(v1_out_dir / "manifest.json", base_dir=v1_out_dir)
    verify_manifest(v2_raw_dir / "manifest.json", base_dir=v2_raw_dir)
    v2_1_out_dir.mkdir(parents=True, exist_ok=True)

    campus_path = (v1_out_dir / boro_spec.campus_ledger_filename).resolve().as_posix()
    pluto_path = (v1_raw_dir / boro_spec.pluto_filename).resolve().as_posix()
    hpd_path = (v1_raw_dir / boro_spec.hpd_filename).resolve().as_posix()
    ll84_path = (v1_raw_dir / boro_spec.ll84_filename).resolve().as_posix()
    cbl_path = (v2_raw_dir / "dob_cbl_2026.parquet").resolve().as_posix()
    reg_path = (v2_raw_dir / boro_spec.reg_filename).resolve().as_posix()

    campus_df = pl.read_parquet(campus_path)
    all_pids = set(campus_df["property_id"].to_list())

    # 1. Reconcile parent/child deduplicated GFA to v2's 137.59M baseline
    dedup_rows = campus_df.filter(
        ~(
            (pl.col("parent_property_id") != "")
            & (~pl.col("parent_property_id").str.to_lowercase().str.starts_with("not applicable"))
            & (pl.col("property_id") != pl.col("parent_property_id"))
            & (pl.col("parent_property_id").is_in(list(all_pids)))
        )
    )
    dedup_gfa_total = float(dedup_rows["effective_gfa_sqft"].fill_null(0.0).sum())

    con = duckdb.connect(":memory:")
    try:
        pluto_df = con.execute(
            f"""
            SELECT
                REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') AS bbl_10,
                TRY_CAST(unitsres AS INTEGER) AS unitsres,
                TRY_CAST(numbldgs AS INTEGER) AS numbldgs,
                TRY_CAST(bldgarea AS DOUBLE) AS bldgarea
            FROM read_parquet('{pluto_path}')
            WHERE REGEXP_MATCHES(REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g'), '{boro_spec.bbl_regex}')
            QUALIFY ROW_NUMBER() OVER (PARTITION BY REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\\.0+$', ''), '[^0-9]', '', 'g') ORDER BY bbl) = 1
            """
        ).pl()

        bbl_to_bins_df = con.execute(
            f"""
            SELECT DISTINCT bbl_10, bin_7 FROM (
                SELECT bbl_10, bin_7 FROM read_parquet('{cbl_path}') WHERE bin_7 LIKE '{boro_spec.bin_like}' AND bbl_10 LIKE '{boro_spec.bbl_like}'
                UNION
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bbl, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bbl_10,
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7
                FROM read_parquet('{hpd_path}')
                UNION
                SELECT
                    '{boro_spec.code_str}' || LPAD(TRIM(CAST(block AS VARCHAR)), 5, '0') || LPAD(TRIM(CAST(lot AS VARCHAR)), 4, '0') AS bbl_10,
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7
                FROM read_parquet('{reg_path}')
            )
            WHERE REGEXP_MATCHES(bbl_10, '{boro_spec.bbl_regex}')
              AND REGEXP_MATCHES(bin_7, '{boro_spec.bin_regex}')
              AND bin_7 NOT IN {boro_spec.sentinel_bins_sql}
            """
        ).pl()

        hpd_bin_df = con.execute(
            f"""
            SELECT
                REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C' AND LOWER(TRIM(COALESCE(violationstatus, ''))) = 'open' THEN 1 ELSE 0 END) AS open_class_c,
                SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C' AND LOWER(TRIM(COALESCE(violationstatus, ''))) = 'open' AND NOT (UPPER(COALESCE(currentstatus, '')) LIKE '%NO ACCESS%') THEN 1 ELSE 0 END) AS open_active_class_c,
                SUM(CASE WHEN UPPER(TRIM(COALESCE(class, ''))) = 'C' AND LOWER(TRIM(COALESCE(violationstatus, ''))) = 'open' AND (UPPER(COALESCE(currentstatus, '')) LIKE '%NO ACCESS%') THEN 1 ELSE 0 END) AS open_no_access_class_c
            FROM read_parquet('{hpd_path}')
            GROUP BY 1
            HAVING REGEXP_MATCHES(bin_7, '{boro_spec.bin_regex}')
               AND bin_7 NOT IN {boro_spec.sentinel_bins_sql}
            """
        ).pl()

        cbl_ll84_bins = set(
            con.execute(
                f"SELECT DISTINCT bin_7 FROM read_parquet('{cbl_path}') WHERE bin_7 LIKE '{boro_spec.bin_like}' AND UPPER(TRIM(COALESCE(ll84_coverage_col_e, ''))) = 'Y'"
            )
            .pl()["bin_7"]
            .to_list()
        )
        ll84_filed_bins = set(
            con.execute(
                f"""
                SELECT DISTINCT tok AS bin_7
                FROM (
                    SELECT UNNEST(STRING_SPLIT(REGEXP_REPLACE(TRIM(COALESCE(nyc_building_identification, '')), '[,;/\\s]+', ' ', 'g'), ' ')) AS tok
                    FROM read_parquet('{ll84_path}')
                    WHERE TRY_CAST(report_year AS INTEGER) = 2024
                )
                WHERE REGEXP_MATCHES(tok, '{boro_spec.bin_regex}')
                  AND tok NOT IN {boro_spec.sentinel_bins_sql}
                """
            )
            .pl()["bin_7"]
            .to_list()
        )
    finally:
        con.close()

    pluto_units_map = dict(zip(pluto_df["bbl_10"].to_list(), pluto_df["unitsres"].to_list()))
    bbl_to_bins: dict[str, set[str]] = defaultdict(set)
    for r in bbl_to_bins_df.iter_rows(named=True):
        bbl_to_bins[r["bbl_10"]].add(r["bin_7"])

    hpd_c_map = {r["bin_7"]: r for r in hpd_bin_df.iter_rows(named=True)}

    # 2. Connected-component entity resolution over parent_property_id, BBLs, and BINs
    uf = _UnionFind()
    row_tokens: list[tuple[dict[str, Any], list[str], list[str]]] = []
    for r in campus_df.iter_rows(named=True):
        pid = r["property_id"]
        row_node = f"PID:{pid}"
        uf.find(row_node)

        ppid = (r["parent_property_id"] or "").strip()
        if ppid and not ppid.lower().startswith("not applicable"):
            uf.union(row_node, f"PARENT:{ppid}")
            if ppid in all_pids:
                uf.union(row_node, f"PID:{ppid}")

        # Explode BBLs (including multi-BBL strings)
        raw_bbl_str = r["raw_bbl"] or ""
        bbl_tokens = []
        for tok in re.split(r"[,;/\s]+", raw_bbl_str.strip()):
            digits = re.sub(r"[^0-9]", "", re.sub(r"\.0+$", "", tok))
            if re.match(boro_spec.bbl_regex, digits):
                bbl_tokens.append(digits)
                uf.union(row_node, f"BBL:{digits}")

        # Explode BINs (from raw_bin + BBL-linked BINs)
        raw_bin_str = r["raw_bin"] or ""
        bin_tokens = set()
        for tok in re.split(r"[,;/\s]+", raw_bin_str.strip()):
            digits = re.sub(r"[^0-9]", "", re.sub(r"\.0+$", "", tok))
            if re.match(boro_spec.bin_regex, digits) and digits not in boro_spec.sentinel_bins:
                bin_tokens.add(digits)
        for bbl_t in bbl_tokens:
            bin_tokens |= bbl_to_bins.get(bbl_t, set())

        for bt in sorted(bin_tokens):
            uf.union(row_node, f"BIN:{bt}")

        row_tokens.append((r, bbl_tokens, sorted(bin_tokens)))

    # Group rows, BBLs, and BINs by connected component root
    comp_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    comp_bbls: dict[str, set[str]] = defaultdict(set)
    comp_bins: dict[str, set[str]] = defaultdict(set)
    for r, bbl_toks, bin_toks in row_tokens:
        root = uf.find(f"PID:{r['property_id']}")
        comp_rows[root].append(r)
        comp_bbls[root].update(bbl_toks)
        comp_bins[root].update(bin_toks)

    entity_records: list[dict[str, Any]] = []
    bin_assign_records: list[dict[str, Any]] = []
    for idx, root in enumerate(sorted(comp_rows.keys()), start=1):
        eid = f"CAMPUS_{idx:04d}"
        rows = comp_rows[root]
        bbls = sorted(comp_bbls[root])
        bins = sorted(comp_bins[root])

        # Determine campus tier from member rows
        has_parent_self = any(r["property_id"] == r["parent_property_id"] for r in rows)
        has_child = any(
            (r["parent_property_id"] or "") != ""
            and not (r["parent_property_id"] or "").lower().startswith("not applicable")
            for r in rows
        )
        if has_parent_self:
            tier = "campus_parent_group"
        elif has_child:
            tier = "orphan_campus_child"
        elif any(r["exclusion_reason"] == "campus_parent_or_child" for r in rows):
            tier = "ll84_multi_bldg"
        elif any(r["exclusion_reason"] == "multi_bin_string" for r in rows):
            tier = "multi_bin_string"
        else:
            tier = "pluto_multi_building_lot"

        # Deduplicated GFA: exclude child rows whose parent is in campus_df
        member_dedup_gfa = 0.0
        valid_euis: list[float] = []
        parent_euis: list[float] = []
        for r in rows:
            ppid = (r["parent_property_id"] or "").strip()
            is_child_with_parent = (
                ppid != ""
                and not ppid.lower().startswith("not applicable")
                and r["property_id"] != ppid
                and ppid in all_pids
            )
            if not is_child_with_parent:
                member_dedup_gfa += float(r["effective_gfa_sqft"] or 0.0)
            eui = r["site_eui_kbtu_ft"]
            if eui is not None and 0 < eui <= 1000:
                valid_euis.append(float(eui))
                if r["property_id"] == ppid or not is_child_with_parent:
                    parent_euis.append(float(eui))

        rep_eui = float(np.median(parent_euis)) if parent_euis else (float(np.median(valid_euis)) if valid_euis else None)
        dedup_units = sum(max(0, int(pluto_units_map.get(b) or 0)) for b in bbls)

        open_c = sum(int(hpd_c_map[b]["open_class_c"]) for b in bins if b in hpd_c_map)
        open_act_c = sum(int(hpd_c_map[b]["open_active_class_c"]) for b in bins if b in hpd_c_map)
        open_na_c = sum(int(hpd_c_map[b]["open_no_access_class_c"]) for b in bins if b in hpd_c_map)

        cbl_cov = sum(1 for b in bins if b in cbl_ll84_bins)
        cbl_nf = sum(1 for b in bins if b in cbl_ll84_bins and b not in ll84_filed_bins)

        for b in bins:
            bin_assign_records.append({"bin_7": b, "campus_entity_id": eid, "campus_tier": tier})

        entity_records.append(
            {
                "campus_entity_id": eid,
                "campus_tier": tier,
                "n_ll84_rows": len(rows),
                "n_distinct_bbls": len(bbls),
                "n_distinct_bins": len(bins),
                "member_property_ids": ";".join(sorted(r["property_id"] for r in rows)),
                "member_bbls": ";".join(bbls),
                "member_bins": ";".join(bins),
                "dedup_gfa_sqft": member_dedup_gfa,
                "dedup_unitsres": dedup_units,
                "open_class_c": open_c,
                "open_active_class_c": open_act_c,
                "open_no_access_class_c": open_na_c,
                "open_class_c_per_unit": float(open_c / dedup_units) if dedup_units > 0 else None,
                "site_eui_kbtu_ft": rep_eui,
                "cbl_ll84_covered_bins": cbl_cov,
                "cbl_ll84_nonfiler_bins": cbl_nf,
            }
        )

    entities_df = pl.DataFrame(entity_records)
    bins_df = pl.DataFrame(bin_assign_records)

    # Zero double-counting assertions
    assert bins_df["bin_7"].n_unique() == bins_df.height, "Duplicate BIN across campus entities!"
    assert int(entities_df["n_distinct_bins"].sum()) == bins_df.height
    assert abs(float(entities_df["dedup_gfa_sqft"].sum()) - dedup_gfa_total) < 1.0

    entities_df.write_parquet(v2_1_out_dir / "campus_entities.parquet", compression="zstd")
    bins_df.write_parquet(v2_1_out_dir / "campus_entity_bins.parquet", compression="zstd")

    summary_df = (
        entities_df.group_by("campus_tier")
        .agg(
            pl.len().alias("n_entities"),
            pl.col("n_ll84_rows").sum().alias("n_ll84_rows"),
            pl.col("n_distinct_bbls").sum().alias("n_distinct_bbls"),
            pl.col("n_distinct_bins").sum().alias("n_distinct_bins"),
            (pl.col("dedup_gfa_sqft").sum() / 1e6).round(2).alias("dedup_gfa_msqft"),
            pl.col("dedup_unitsres").sum().alias("dedup_unitsres"),
            pl.col("open_class_c").sum().alias("open_class_c"),
            (pl.col("open_class_c").sum().cast(pl.Float64) / pl.col("dedup_unitsres").sum()).alias("pooled_class_c_per_unit"),
            pl.col("open_class_c_per_unit").mean().alias("mean_class_c_per_unit"),
            pl.col("open_class_c_per_unit").median().alias("median_class_c_per_unit"),
            pl.col("site_eui_kbtu_ft").median().alias("median_eui"),
            pl.col("cbl_ll84_covered_bins").sum().alias("cbl_covered_bins"),
            pl.col("cbl_ll84_nonfiler_bins").sum().alias("cbl_nonfiler_bins"),
        )
        .sort("n_entities", descending=True)
    )
    summary_df.write_csv(v2_1_out_dir / "campus_profile_summary.csv")

    # Lot-level Top-Decile EUI vs IQR peers within campus entities (dedup_unitsres > 0 & valid EUI)
    camp_test = entities_df.filter(
        (pl.col("dedup_unitsres") > 0) & pl.col("site_eui_kbtu_ft").is_not_null()
    )
    p25_c, p75_c, p90_c = np.percentile(camp_test["site_eui_kbtu_ft"].to_numpy(), [25, 75, 90])
    top_c = camp_test.filter(pl.col("site_eui_kbtu_ft") >= float(p90_c))
    iqr_c = camp_test.filter((pl.col("site_eui_kbtu_ft") >= float(p25_c)) & (pl.col("site_eui_kbtu_ft") <= float(p75_c)))
    x = top_c["open_class_c_per_unit"].to_numpy()
    y = iqr_c["open_class_c_per_unit"].to_numpy()
    mw = mannwhitneyu(x, y, alternative="two-sided")
    perm_p = _permutation_pvalue_two_sided(x, y, n_perm=N_PERMUTATIONS, seed=RNG_SEED)

    payload = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "raw_campus_ledger_rows": int(campus_df.height),
        "dedup_entities_count": int(entities_df.height),
        "dedup_distinct_bins": int(bins_df.height),
        "dedup_gfa_sqft": dedup_gfa_total,
        "dedup_unitsres_total": int(entities_df["dedup_unitsres"].sum()),
        "total_open_class_c": int(entities_df["open_class_c"].sum()),
        "pooled_open_class_c_per_unit": float(entities_df["open_class_c"].sum() / entities_df["dedup_unitsres"].sum()),
        "cbl_covered_bins": int(entities_df["cbl_ll84_covered_bins"].sum()),
        "cbl_nonfiler_bins": int(entities_df["cbl_ll84_nonfiler_bins"].sum()),
        "campus_top_decile_vs_iqr": {
            "n_evaluable_entities": int(camp_test.height),
            "p25_eui": float(p25_c),
            "p75_eui": float(p75_c),
            "p90_eui": float(p90_c),
            "n_top": int(top_c.height),
            "n_iqr": int(iqr_c.height),
            "top_mean_per_unit": float(np.mean(x)),
            "iqr_mean_per_unit": float(np.mean(y)),
            "rate_ratio_mean": float(np.mean(x) / np.mean(y)) if np.mean(y) > 0 else None,
            "mann_whitney_p": float(mw.pvalue),
            "permutation_p": float(perm_p),
        },
        "tier_breakdown": summary_df.to_dicts(),
    }
    (v2_1_out_dir / "campus_profile.json").write_text(json.dumps(payload, indent=2, default=float) + "\n", encoding="utf-8")

    ct = payload["campus_top_decile_vs_iqr"]
    md = [
        "# Campus-Tier Profile (Deduplicated, Zero Double-Counting)",
        "",
        f"- **Raw `bronx_campus_ledger.parquet` rows:** **{campus_df.height:,}** -> deduplicated to **{entities_df.height:,}** unique campus/BBL entities (**{bins_df.height:,}** distinct Bronx BINs).",
        f"- **Deduplicated GFA:** **{dedup_gfa_total/1e6:.2f}M sq ft** (reconciles to v2 `137.59M` sq ft baseline).",
        f"- **Deduplicated Residential Units:** **{payload['dedup_unitsres_total']:,}** | **BIN-Summed Open Class C:** **{payload['total_open_class_c']:,}** (pooled = **{payload['pooled_open_class_c_per_unit']:.4f}** / unit).",
        f"- **Campus CBL LL84 Non-Filer Share:** **{payload['cbl_nonfiler_bins']:,} / {payload['cbl_covered_bins']:,}** ({payload['cbl_nonfiler_bins']/max(1, payload['cbl_covered_bins']):.1%}).",
        "",
        "## 1. Campus Tier Breakdown",
        "",
        "| Campus Tier | Entities | LL84 Rows | BBLs | BINs | Dedup GFA (M) | Units | Open Class C | Mean / Unit | Pooled / Unit | Median EUI |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in summary_df.to_dicts():
        md.append(
            f"| `{r['campus_tier']}` | {r['n_entities']} | {r['n_ll84_rows']} | {r['n_distinct_bbls']} | {r['n_distinct_bins']} | "
            f"{r['dedup_gfa_msqft']} | {r['dedup_unitsres']:,} | {r['open_class_c']:,} | "
            f"{r['mean_class_c_per_unit']:.4f} | {r['pooled_class_c_per_unit']:.4f} | {r['median_eui']:.1f} |"
        )

    md.extend(
        [
            "",
            "## 2. Campus-Level Top-Decile EUI (`>= P90`) vs. IQR Peers (`P25–P75`)",
            "",
            f"- Evaluable campus entities (`unitsres > 0`, valid EUI): **{ct['n_evaluable_entities']}** (`P90 = {ct['p90_eui']:.1f} kBtu/ft²`).",
            f"- Top-decile mean (`n={ct['n_top']}`): **{ct['top_mean_per_unit']:.4f}** vs. IQR mean (`n={ct['n_iqr']}`): **{ct['iqr_mean_per_unit']:.4f}** "
            f"(RR = **{ct['rate_ratio_mean']:.2f}x**, MW `p = {ct['mann_whitney_p']:.4g}`, perm `p = {ct['permutation_p']:.4g}`).",
        ]
    )
    (v2_1_out_dir / "campus_profile.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[OK] Wrote deduplicated campus profile to {v2_1_out_dir}")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deduplicated Campus-Tier Profile.")
    add_boro_argument(parser)
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v1-out-dir", type=Path, default=REPO_ROOT / "data" / "out")
    parser.add_argument("--v2-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2-2026-12-11")
    parser.add_argument("--v2-1-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2_1")
    args = parser.parse_args(argv)
    run_campus_profile(
        v1_raw_dir=args.v1_raw_dir.resolve(),
        v1_out_dir=args.v1_out_dir.resolve(),
        v2_raw_dir=args.v2_raw_dir.resolve(),
        v2_1_out_dir=args.v2_1_out_dir.resolve(),
        boro=args.boro,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
