"""Immutable v2.1 raw downloader -> data/raw/v2_1-2026-12-11/ Parquet + manifest.json."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import Any

from src.boro import add_boro_argument, get_borough
from src.ingest import download_socrata_to_parquet
from src.receipts import (
    ManifestVerificationError,
    make_entry,
    sha256_file,
    verify_manifest,
    write_manifest,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = REPO_ROOT / "EXPERIMENT_SPEC.md"
PROTOCOL_PATH = REPO_ROOT / "RED_TEAM_PROTOCOL.md"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Immutable v2.1 raw data ingestion (HPD Vacate + DOB Major Jobs).")
    add_boro_argument(parser)
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v2-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2-2026-12-11")
    parser.add_argument("--v2-1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2_1-2026-12-11")
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args(argv)

    v1_manifest = args.v1_raw_dir.resolve() / "manifest.json"
    v2_manifest = args.v2_raw_dir.resolve() / "manifest.json"
    verify_manifest(v1_manifest, base_dir=args.v1_raw_dir.resolve())
    verify_manifest(v2_manifest, base_dir=args.v2_raw_dir.resolve())

    raw_dir = args.v2_1_raw_dir.resolve()
    manifest_path = raw_dir / "manifest.json"
    if manifest_path.is_file() and args.skip_existing:
        try:
            verify_manifest(manifest_path, base_dir=raw_dir)
            print(f"[SKIP] Verified existing v2.1 raw manifest at {manifest_path}")
            return 0
        except ManifestVerificationError as exc:
            print(f"[FAIL] Existing v2.1 manifest failed verification: {exc}", file=sys.stderr)
            return 1

    if raw_dir.exists() and any(raw_dir.iterdir()):
        if not args.force:
            print(f"[FAIL] {raw_dir} already exists and is non-empty. Use --skip-existing or --force.", file=sys.stderr)
            return 1
        shutil.rmtree(raw_dir)

    boro_spec = get_borough(args.boro)
    raw_dir.mkdir(parents=True, exist_ok=True)
    datasets = [
        {
            "name": f"hpd_vacate_orders_{boro_spec.slug}",
            "dataset_id": "tb8q-a3ar",
            "where": f"boro_short_name='{boro_spec.pluto_code}'",
            "filename": boro_spec.vac_filename,
        },
        {
            "name": f"dob_major_jobs_{boro_spec.slug}",
            "dataset_id": "ic3t-wcy2",
            "where": f"borough='{boro_spec.dob_jobs_upper}' AND job_type IN ('A1', 'DM', 'NB')",
            "filename": boro_spec.dob_jobs_filename,
        },
    ]

    entries: list[dict[str, Any]] = []
    for ds in datasets:
        out_path = raw_dir / ds["filename"]
        meta = download_socrata_to_parquet(
            dataset_id=ds["dataset_id"],
            name=ds["name"],
            where_clause=ds["where"],
            out_parquet=out_path,
            timeout=args.timeout,
        )
        entries.append(
            make_entry(
                out_path,
                raw_dir,
                source=meta["source_url"],
                row_count=meta["actual_rows"],
                metadata=meta,
            )
        )

    write_manifest(
        manifest_path,
        entries,
        run_metadata={
            "scope": f"{boro_spec.slug}_v2_1_micro_audits",
            "v1_raw_manifest_sha256": sha256_file(v1_manifest),
            "v2_raw_manifest_sha256": sha256_file(v2_manifest),
            "red_team_protocol_sha256": sha256_file(PROTOCOL_PATH) if PROTOCOL_PATH.is_file() else None,
        },
        spec_path=SPEC_PATH if SPEC_PATH.is_file() else None,
    )
    verify_manifest(manifest_path, base_dir=raw_dir)
    print(f"[OK] v2.1 raw ingestion complete and verified: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
