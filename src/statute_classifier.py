"""Zero-LLM deterministic NYC Housing Maintenance Code (HMC) statute classifier + 150-row blind gold set."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import polars as pl

from src.receipts import verify_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent

CATEGORIES = (
    "heating_hot_water",
    "envelope_moisture_mold",
    "electrical_fire",
    "pest_sanitation",
    "lead_asbestos_structural",
    "other_ambiguous",
)

# Order-number primary mapping (deterministic NYC HPD order codes)
ORDER_MAP: dict[str, str] = {
    # Heating & Hot Water
    "666": "heating_hot_water",
    "670": "heating_hot_water",
    "671": "heating_hot_water",
    "672": "heating_hot_water",
    "664": "heating_hot_water",
    "665": "heating_hot_water",
    "667": "heating_hot_water",
    "668": "heating_hot_water",
    "669": "heating_hot_water",
    # Envelope / Moisture / Mold / Plumbing Leaks
    "550": "envelope_moisture_mold",
    "551": "envelope_moisture_mold",
    "552": "envelope_moisture_mold",
    "581": "envelope_moisture_mold",
    "582": "envelope_moisture_mold",
    "583": "envelope_moisture_mold",
    # Electrical / Fire / Gas / Egress
    "510": "electrical_fire",
    "526": "electrical_fire",
    "530": "electrical_fire",
    "531": "electrical_fire",
    "701": "electrical_fire",
    "702": "electrical_fire",
    "703": "electrical_fire",
    "742": "electrical_fire",
    "743": "electrical_fire",
    # Pest / Sanitation / Sewage
    "567": "pest_sanitation",
    "568": "pest_sanitation",
    "569": "pest_sanitation",
    "570": "pest_sanitation",
    "571": "pest_sanitation",
    "572": "pest_sanitation",
    # Lead / Asbestos / Structural / Window Guards / Locks
    "501": "lead_asbestos_structural",
    "502": "lead_asbestos_structural",
    "505": "lead_asbestos_structural",
    "506": "lead_asbestos_structural",
    "508": "lead_asbestos_structural",
    "555": "lead_asbestos_structural",
    "616": "lead_asbestos_structural",
    "617": "lead_asbestos_structural",
    "624": "lead_asbestos_structural",
    "625": "lead_asbestos_structural",
    "790": "lead_asbestos_structural",
}

STATUTE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "heating_hot_water",
        re.compile(
            r"(?:27-202[89]|27-203[0-3]|PROVIDE\s+(?:AN\s+)?ADEQUATE\s+SUPPLY\s+OF\s+(?:HEAT|HOT\s+WATER)"
            r"|HOT\s+WATER\s+AT\s+ALL|HEATING\s+SYSTEM|BOILER\s+ROOM|RADIATOR|FURNACE|NO\s+HEAT)",
            re.IGNORECASE,
        ),
    ),
    (
        "envelope_moisture_mold",
        re.compile(
            r"(?:27-2017\.3|27-2026|27-2027|VISIBLE\s+MOLD|MOLD\s+CONDITION|WATER\s+LEAK|LEAKING\s+(?:ROOF|PIPE|CEILING|WALL)"
            r"|MOISTURE|DAMPNESS|SEEPAGE|WEATHERPROOF|BROKEN\s+OR\s+DEFECTIVE\s+ROOF)",
            re.IGNORECASE,
        ),
    ),
    (
        "electrical_fire",
        re.compile(
            r"(?:27-203[7-9]|27-204[01](?:\.1)?|27-204[56]|27-2070|SELF-?CLOSING\s+DOOR|SMOKE\s+(?:DETECTOR|ALARM)"
            r"|CARBON\s+MONOXIDE|FIRE\s+(?:ESCAPE|DAMAGE|EXIT|DOOR)|EGRESS|BULKHEAD\s+DOOR|ADEQUATE\s+SUPPLY\s+OF\s+GAS"
            r"|GAS\s+LEAK|ELECTRICAL\s+(?:OUTLET|WIRING|HAZARD)|EXPOSED\s+WIRING|SPRINKLER)",
            re.IGNORECASE,
        ),
    ),
    (
        "pest_sanitation",
        re.compile(
            r"(?:27-2017(?:\.[12458])?(?!\.3)|27-201[89]|27-202[0-2]|INFESTATION|ROACH|COCKROACH|MICE|MOUSE|RATS?\b"
            r"|VERMIN|BEDBUG|GARBAGE|REFUSE|SEWAGE|STOPPAGE|WATER\s+CLOSET|FLUSHOMETER|UNSANITARY)",
            re.IGNORECASE,
        ),
    ),
    (
        "lead_asbestos_structural",
        re.compile(
            r"(?:27-2056(?:\.\d+)?|27-2013|27-2043\.1|LEAD-?BASED\s+PAINT|PEELING\s+LEAD|ASBESTOS|WINDOW\s+GUARD"
            r"|ROTTED\s+WOOD|PLASTERED\s+SURFACES|COLLAPS|STRUCTURAL|LOCK\s+SET|ENTRANCE\s+DOOR|HANDRAIL)",
            re.IGNORECASE,
        ),
    ),
]


def classify_hmc_violation(ordernumber: str | None, novdescription: str | None) -> tuple[str, list[str], bool]:
    """Deterministically classify a violation into one primary HMC category + matched list."""
    ord_clean = (ordernumber or "").strip()
    desc = novdescription or ""

    matched: list[str] = []
    if ord_clean in ORDER_MAP:
        matched.append(ORDER_MAP[ord_clean])

    for cat, pat in STATUTE_PATTERNS:
        if pat.search(desc) and cat not in matched:
            matched.append(cat)

    if not matched:
        return "other_ambiguous", ["other_ambiguous"], False

    primary = matched[0]
    return primary, matched, len(matched) > 1


def run_statute_classifier(*, v1_raw_dir: Path, v2_out_dir: Path) -> dict[str, Any]:
    """Classify all Bronx Class C violations and export BIN counts + 150-row blind gold set."""
    verify_manifest(v1_raw_dir / "manifest.json", base_dir=v1_raw_dir)
    v2_out_dir.mkdir(parents=True, exist_ok=True)
    hpd_path = (v1_raw_dir / "hpd_bronx.parquet").resolve().as_posix()

    con = duckdb.connect(":memory:")
    try:
        df = con.execute(
            f"""
            SELECT
                TRIM(violationid) AS violationid,
                REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
                REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bbl, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bbl_10,
                TRIM(COALESCE(ordernumber, '')) AS ordernumber,
                TRIM(COALESCE(inspectiondate, '')) AS inspectiondate,
                LOWER(TRIM(COALESCE(violationstatus, ''))) AS vstatus,
                UPPER(COALESCE(currentstatus, '')) LIKE '%NO ACCESS%' AS is_no_access,
                COALESCE(novdescription, '') AS novdescription
            FROM read_parquet('{hpd_path}')
            WHERE UPPER(TRIM(COALESCE(class, ''))) = 'C'
            """
        ).pl()
    finally:
        con.close()

    orders = df["ordernumber"].to_list()
    descs = df["novdescription"].to_list()

    primaries: list[str] = []
    matched_strs: list[str] = []
    multi_flags: list[bool] = []
    for o, d in zip(orders, descs):
        p, m, is_multi = classify_hmc_violation(o, d)
        primaries.append(p)
        matched_strs.append("|".join(m))
        multi_flags.append(is_multi)

    classified = df.with_columns(
        pl.Series("statute_category", primaries),
        pl.Series("matched_categories", matched_strs),
        pl.Series("is_multi_cause", multi_flags),
    )

    # Summary CSV (all Class C & open Class C)
    summary_df = (
        classified.group_by("statute_category")
        .agg(
            pl.len().alias("total_class_c"),
            (pl.col("vstatus") == "open").sum().alias("open_class_c"),
            ((pl.col("vstatus") == "open") & (~pl.col("is_no_access"))).sum().alias("open_active_class_c"),
            pl.col("is_multi_cause").sum().alias("multi_cause_count"),
        )
        .sort("total_class_c", descending=True)
    )
    summary_df.write_csv(v2_out_dir / "statute_classification_summary.csv")

    # Per-BIN open Class C counts by statute category
    valid_open = classified.filter(
        (pl.col("vstatus") == "open")
        & pl.col("bin_7").str.contains(r"^[1-5][0-9]{6}$")
        & (~pl.col("bin_7").is_in(["1000000", "2000000", "3000000", "4000000", "5000000", "2999999", "3999999"]))
    )
    pivoted = (
        valid_open.group_by(["bin_7", "statute_category"])
        .agg(pl.len().alias("cnt"))
        .pivot(on="statute_category", index="bin_7", values="cnt")
        .fill_null(0)
    )
    for cat in CATEGORIES:
        if cat not in pivoted.columns:
            pivoted = pivoted.with_columns(pl.lit(0).alias(cat))

    bin_counts = pivoted.select(
        "bin_7",
        *[pl.col(c).cast(pl.Int64).alias(f"open_c_{c}") for c in CATEGORIES],
        (pl.col("heating_hot_water") + pl.col("envelope_moisture_mold")).cast(pl.Int64).alias("open_class_c_thermal"),
        (pl.col("electrical_fire") + pl.col("pest_sanitation") + pl.col("lead_asbestos_structural"))
        .cast(pl.Int64)
        .alias("open_class_c_nonthermal"),
    )
    bin_counts.write_parquet(v2_out_dir / "bin_statute_counts.parquet", compression="zstd")

    # Stratified 150-row blind gold set (seed=42)
    rng = np.random.default_rng(42)
    open_pool = valid_open.with_row_index("pool_idx")

    # Rare ordernumbers = bottom quartile of frequency among open Class C
    ord_freq = open_pool.group_by("ordernumber").agg(pl.len().alias("ord_n"))
    q25_ord = float(ord_freq["ord_n"].quantile(0.25))
    rare_orders = set(ord_freq.filter(pl.col("ord_n") <= q25_ord)["ordernumber"].to_list())

    selected_indices: set[int] = set()
    stratum_tags: dict[int, str] = {}

    def _sample_stratum(sub_df: pl.DataFrame, target_n: int, label: str) -> None:
        avail = [i for i in sub_df["pool_idx"].to_list() if i not in selected_indices]
        if not avail:
            return
        take = min(target_n, len(avail))
        chosen = rng.choice(avail, size=take, replace=False)
        for idx in chosen:
            idx_i = int(idx)
            selected_indices.add(idx_i)
            stratum_tags[idx_i] = label

    # 20 from each of the 6 categories (120) + 15 multi-cause + 15 rare orders = 150
    for cat in CATEGORIES:
        _sample_stratum(open_pool.filter(pl.col("statute_category") == cat), 20, f"cat_{cat}")
    _sample_stratum(open_pool.filter(pl.col("is_multi_cause")), 15, "multi_cause")
    _sample_stratum(open_pool.filter(pl.col("ordernumber").is_in(list(rare_orders))), 15, "rare_order")

    if len(selected_indices) < 150:
        _sample_stratum(open_pool, 150 - len(selected_indices), "backfill")

    gold_df = (
        open_pool.filter(pl.col("pool_idx").is_in(list(selected_indices)))
        .sort("violationid")
        .head(150)
        .with_row_index("gold_id", offset=1)
    )

    # Unlabeled blind CSV (zero predicted statute tags!)
    gold_unlabeled = gold_df.select(
        "gold_id",
        "violationid",
        "bin_7",
        "bbl_10",
        "ordernumber",
        "inspectiondate",
        "novdescription",
        pl.lit("").alias("human_label"),
        pl.lit("").alias("human_notes"),
    )
    gold_unlabeled.write_csv(v2_out_dir / "gold_set_150_unlabeled.csv")

    # Sealed key CSV
    strata = [stratum_tags[i] for i in gold_df["pool_idx"].to_list()]
    gold_key = gold_df.select(
        "gold_id",
        "violationid",
        pl.Series("stratum", strata),
        pl.col("statute_category").alias("deterministic_label"),
        "matched_categories",
    )
    gold_key.write_csv(v2_out_dir / "gold_set_150_key_sealed.csv")

    print(
        f"[OK] Classified {classified.height:,} Class C rows; wrote bin_statute_counts.parquet "
        f"({bin_counts.height:,} BINs) and gold_set_150_unlabeled.csv ({gold_unlabeled.height} rows)"
    )
    return {
        "total_class_c": int(classified.height),
        "open_class_c_valid_bin": int(valid_open.height),
        "distinct_bins": int(bin_counts.height),
        "gold_set_rows": int(gold_unlabeled.height),
        "summary": summary_df.to_dicts(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Zero-LLM HMC statute classifier.")
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    args = parser.parse_args(argv)
    run_statute_classifier(v1_raw_dir=args.v1_raw_dir.resolve(), v2_out_dir=args.v2_out_dir.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
