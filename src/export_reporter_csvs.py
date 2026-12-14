"""Export per-borough human-readable reporter CSVs from frozen v3/Bronx outputs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb
import polars as pl

REPO_ROOT = Path(__file__).resolve().parent.parent
REPORTER_DIR = REPO_ROOT / "reporter"

OUTPUT_COLUMNS = [
    "street_address",
    "bbl",
    "bin",
    "registered_owner",
    "managing_agent",
    "year_built",
    "delinquent_non_filer",
    "open_class_c_count",
    "class_c_per_unit",
]


@dataclass(frozen=True)
class BoroughExportSpec:
    slug: str
    audit_path: Path
    nonfilers_path: Path
    regs_path: Path
    contacts_path: Path


BOROUGH_SPECS: tuple[BoroughExportSpec, ...] = (
    BoroughExportSpec(
        slug="manhattan",
        audit_path=REPO_ROOT / "data/out/v3_citywide/boro_1_manhattan/v1/manhattan_bin_audit.parquet",
        nonfilers_path=REPO_ROOT / "data/out/v3_citywide/boro_1_manhattan/v2_1/pre1940_nonfilers_classified.csv",
        regs_path=REPO_ROOT / "data/raw/v3_citywide/hpd_registrations_manhattan.parquet",
        contacts_path=REPO_ROOT / "data/raw/v3_citywide/hpd_contacts.parquet",
    ),
    BoroughExportSpec(
        slug="brooklyn",
        audit_path=REPO_ROOT / "data/out/v3_citywide/boro_3_brooklyn/v1/brooklyn_bin_audit.parquet",
        nonfilers_path=REPO_ROOT / "data/out/v3_citywide/boro_3_brooklyn/v2_1/pre1940_nonfilers_classified.csv",
        regs_path=REPO_ROOT / "data/raw/v3_citywide/hpd_registrations_brooklyn.parquet",
        contacts_path=REPO_ROOT / "data/raw/v3_citywide/hpd_contacts.parquet",
    ),
    BoroughExportSpec(
        slug="queens",
        audit_path=REPO_ROOT / "data/out/v3_citywide/boro_4_queens/v1/queens_bin_audit.parquet",
        nonfilers_path=REPO_ROOT / "data/out/v3_citywide/boro_4_queens/v2_1/pre1940_nonfilers_classified.csv",
        regs_path=REPO_ROOT / "data/raw/v3_citywide/hpd_registrations_queens.parquet",
        contacts_path=REPO_ROOT / "data/raw/v3_citywide/hpd_contacts.parquet",
    ),
    BoroughExportSpec(
        slug="bronx",
        audit_path=REPO_ROOT / "data/out/bronx_bin_audit.parquet",
        nonfilers_path=REPO_ROOT / "data/out/v2_1/pre1940_nonfilers_classified.csv",
        regs_path=REPO_ROOT / "data/raw/v2-2026-12-11/hpd_registrations_bronx.parquet",
        contacts_path=REPO_ROOT / "data/raw/v2-2026-12-11/hpd_contacts.parquet",
    ),
    BoroughExportSpec(
        slug="staten_island",
        audit_path=REPO_ROOT / "data/out/v3_citywide/boro_5_staten_island/v1/staten_island_bin_audit.parquet",
        nonfilers_path=REPO_ROOT / "data/out/v3_citywide/boro_5_staten_island/v2_1/pre1940_nonfilers_classified.csv",
        regs_path=REPO_ROOT / "data/raw/v3_citywide/hpd_registrations_staten_island.parquet",
        contacts_path=REPO_ROOT / "data/raw/v3_citywide/hpd_contacts.parquet",
    ),
)


def _load_borough_base(spec: BoroughExportSpec) -> pl.DataFrame:
    """Combine included LL84 filers and verified truly_delinquent pre-1940 non-filers."""
    audit_df = pl.read_parquet(spec.audit_path).select(
        pl.col("bin_7").cast(pl.Utf8).str.strip_chars().alias("bin"),
        pl.col("bbl_10").cast(pl.Utf8).str.strip_chars().alias("bbl"),
        pl.when(pl.col("pluto_address").cast(pl.Utf8).str.strip_chars().fill_null("") != "")
        .then(pl.col("pluto_address").cast(pl.Utf8).str.strip_chars())
        .otherwise(pl.col("address_1").cast(pl.Utf8).str.strip_chars().fill_null(""))
        .alias("street_address"),
        pl.col("pluto_ownername").cast(pl.Utf8).str.strip_chars().fill_null("").alias("pluto_ownername"),
        pl.col("pluto_yearbuilt").cast(pl.Int64).alias("year_built_int"),
        pl.lit("false").alias("delinquent_non_filer"),
        pl.col("open_class_c").cast(pl.Float64).round(0).cast(pl.Int64).alias("open_class_c_count"),
        pl.col("open_class_c_per_unit").cast(pl.Float64).alias("class_c_per_unit_num"),
    )

    nf_raw = pl.read_csv(spec.nonfilers_path, infer_schema_length=0)
    td_df = nf_raw.filter(pl.col("delinquency_class") == "truly_delinquent").select(
        pl.col("bin_7").cast(pl.Utf8).str.strip_chars().alias("bin"),
        pl.col("bbl_10").cast(pl.Utf8).str.strip_chars().alias("bbl"),
        pl.col("pluto_address").cast(pl.Utf8).str.strip_chars().fill_null("").alias("street_address"),
        pl.col("pluto_ownername").cast(pl.Utf8).str.strip_chars().fill_null("").alias("pluto_ownername"),
        pl.col("pluto_yearbuilt").cast(pl.Int64).alias("year_built_int"),
        pl.lit("true").alias("delinquent_non_filer"),
        pl.col("open_class_c").cast(pl.Float64).round(0).cast(pl.Int64).alias("open_class_c_count"),
        pl.col("open_class_c_per_unit").cast(pl.Float64).alias("class_c_per_unit_num"),
    )

    audit_bins = set(audit_df["bin"].to_list())
    td_bins = set(td_df["bin"].to_list())
    overlap = audit_bins & td_bins
    assert not overlap, f"{spec.slug}: BIN overlap between filers and truly_delinquent: {sorted(overlap)[:5]}"

    combined = pl.concat([audit_df, td_df], how="vertical")
    assert combined["bin"].n_unique() == combined.height, f"{spec.slug}: duplicate BINs in combined frame"
    assert all(len(b) == 7 and b.isdigit() for b in combined["bin"].to_list()), f"{spec.slug}: invalid 7-digit BIN"
    return combined


def _lookup_hpd_contacts(spec: BoroughExportSpec, bins: list[str]) -> pl.DataFrame:
    """Resolve latest HPD registration owner and managing agent per 7-digit BIN."""
    con = duckdb.connect(":memory:")
    try:
        con.register("target_bins", pl.DataFrame({"bin": bins}))
        regs_p = spec.regs_path.resolve().as_posix()
        contacts_p = spec.contacts_path.resolve().as_posix()
        return con.execute(
            f"""
            WITH regs AS (
                SELECT
                    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') AS bin,
                    TRIM(registrationid) AS registrationid
                FROM read_parquet('{regs_p}')
                WHERE REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g') IN (SELECT bin FROM target_bins)
                QUALIFY ROW_NUMBER() OVER (
                    PARTITION BY REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\\.0+$', ''), '[^0-9]', '', 'g')
                    ORDER BY TRY_CAST(lastregistrationdate AS DATE) DESC NULLS LAST, TRY_CAST(registrationid AS BIGINT) DESC NULLS LAST
                ) = 1
            ),
            contacts AS (
                SELECT
                    TRIM(registrationid) AS registrationid,
                    TRIM(COALESCE(type, '')) AS type,
                    COALESCE(
                        NULLIF(TRIM(COALESCE(corporationname, '')), ''),
                        NULLIF(TRIM(CONCAT_WS(' ', NULLIF(TRIM(COALESCE(firstname, '')), ''), NULLIF(TRIM(COALESCE(lastname, '')), ''))), '')
                    ) AS entity
                FROM read_parquet('{contacts_p}')
                WHERE TRIM(registrationid) IN (SELECT registrationid FROM regs)
            ),
            reg_summary AS (
                SELECT
                    registrationid,
                    COALESCE(
                        STRING_AGG(DISTINCT entity, '; ' ORDER BY entity) FILTER (WHERE type IN ('CorporateOwner', 'IndividualOwner') AND entity IS NOT NULL),
                        STRING_AGG(DISTINCT entity, '; ' ORDER BY entity) FILTER (WHERE type = 'HeadOfficer' AND entity IS NOT NULL)
                    ) AS hpd_owner,
                    COALESCE(
                        STRING_AGG(DISTINCT entity, '; ' ORDER BY entity) FILTER (WHERE type = 'Agent' AND entity IS NOT NULL),
                        STRING_AGG(DISTINCT entity, '; ' ORDER BY entity) FILTER (WHERE type = 'SiteManager' AND entity IS NOT NULL)
                    ) AS hpd_agent
                FROM contacts
                GROUP BY 1
            )
            SELECT
                t.bin,
                rs.hpd_owner,
                rs.hpd_agent
            FROM target_bins t
            LEFT JOIN regs r ON t.bin = r.bin
            LEFT JOIN reg_summary rs ON r.registrationid = rs.registrationid
            """
        ).pl()
    finally:
        con.close()


def export_borough(spec: BoroughExportSpec, out_dir: Path = REPORTER_DIR) -> Path:
    """Build and write one borough's sorted reporter CSV."""
    base_df = _load_borough_base(spec)
    hpd_df = _lookup_hpd_contacts(spec, base_df["bin"].to_list())

    merged = (
        base_df.join(hpd_df, on="bin", how="left")
        .with_columns(
            pl.coalesce(
                pl.col("hpd_owner"),
                pl.when(pl.col("pluto_ownername") != "").then(pl.col("pluto_ownername")).otherwise(None),
                pl.lit(""),
            ).alias("registered_owner"),
            pl.coalesce(pl.col("hpd_agent"), pl.lit("")).alias("managing_agent"),
            pl.when(pl.col("year_built_int").is_not_null() & (pl.col("year_built_int") > 0))
            .then(pl.col("year_built_int").cast(pl.Utf8))
            .otherwise(pl.lit(""))
            .alias("year_built"),
        )
        .sort(
            by=["class_c_per_unit_num", "open_class_c_count", "bin"],
            descending=[True, True, False],
        )
        .with_columns(
            pl.col("class_c_per_unit_num")
            .map_elements(lambda x: f"{x:.4f}", return_dtype=pl.Utf8)
            .alias("class_c_per_unit")
        )
        .select(OUTPUT_COLUMNS)
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{spec.slug}_buildings.csv"
    merged.write_csv(out_path)
    return out_path


def main() -> int:
    for spec in BOROUGH_SPECS:
        out_path = export_borough(spec)
        df = pl.read_csv(out_path, infer_schema_length=0)
        nf_n = df.filter(pl.col("delinquent_non_filer") == "true").height
        print(f"Wrote {out_path.relative_to(REPO_ROOT)} | rows={df.height} | delinquent_non_filer={nf_n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
