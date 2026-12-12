"""Immutable v3 citywide holdout raw downloader (MN=1, BK=3, QN=4, SI=5; Bronx=2 strictly excluded)."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import Any

from src.boro import get_borough
from src.ingest import download_socrata_to_parquet
from src.receipts import (
    ManifestVerificationError,
    make_entry,
    parquet_row_count,
    sha256_file,
    verify_manifest,
    write_manifest,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = REPO_ROOT / "EXPERIMENT_SPEC.md"
PREDICTIONS_PATH = REPO_ROOT / "REPLICATION_PREDICTIONS.md"
CLASSIFIER_PATH = REPO_ROOT / "src" / "statute_classifier.py"
HOLDOUT_BOROS: tuple[int, ...] = (1, 3, 4, 5)


def ingest_citywide_holdout(
    *,
    raw_dir: Path,
    v2_raw_dir: Path,
    resume: bool = False,
    force: bool = False,
    timeout: float = 600.0,
) -> Path:
    """Acquire holdout raw Parquets for MN/BK/QN/SI, reuse verified CBL+contacts, and sign manifest."""
    v2_manifest_path = v2_raw_dir / "manifest.json"
    v2_payload = verify_manifest(v2_manifest_path, base_dir=v2_raw_dir)
    v2_entries = {e["path"]: e for e in v2_payload["entries"]}

    manifest_path = raw_dir / "manifest.json"
    if raw_dir.exists() and any(raw_dir.iterdir()) and not resume:
        if not force:
            raise RuntimeError(f"{raw_dir} already exists and is non-empty. Use --resume or --force.")
        shutil.rmtree(raw_dir)

    raw_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []

    # 1. Reuse already-citywide verified files from data/raw/v2-2026-12-11/
    shared_hashes: dict[str, str] = {}
    for shared_name in ("dob_cbl_2026.parquet", "hpd_contacts.parquet"):
        src_path = v2_raw_dir / shared_name
        dst_path = raw_dir / shared_name
        expected_sha = v2_entries[shared_name]["sha256"]
        if resume and dst_path.is_file() and sha256_file(dst_path) == expected_sha:
            print(f"[RESUME] Verified existing {shared_name}", flush=True)
        else:
            shutil.copy2(src_path, dst_path)
            actual_sha = sha256_file(dst_path)
            if actual_sha != expected_sha:
                raise RuntimeError(f"SHA-256 mismatch copying {shared_name}: {actual_sha} != {expected_sha}")
            print(f"[COPY] {shared_name} verified ({parquet_row_count(dst_path):,} rows)", flush=True)
        shared_hashes[shared_name] = expected_sha
        entries.append(
            make_entry(
                dst_path,
                raw_dir,
                source=v2_entries[shared_name]["source"],
                row_count=parquet_row_count(dst_path),
                metadata=v2_entries[shared_name].get("metadata"),
            )
        )

    # 2. Download 6 datasets per holdout borough (1, 3, 4, 5) — NEVER 2 (Bronx)
    for boro in HOLDOUT_BOROS:
        spec = get_borough(boro)
        datasets = [
            {
                "name": f"ll84_{spec.slug}",
                "dataset_id": "5zyy-y8am",
                "where": spec.ll84_socrata_where,
                "filename": spec.ll84_filename,
            },
            {
                "name": f"pluto_{spec.slug}",
                "dataset_id": "64uk-42ks",
                "where": f"borough='{spec.pluto_code}'",
                "filename": spec.pluto_filename,
            },
            {
                "name": f"hpd_{spec.slug}",
                "dataset_id": "wvxf-dwi5",
                "where": f"boroid={spec.code} AND class='C'",
                "filename": spec.hpd_filename,
            },
            {
                "name": f"hpd_registrations_{spec.slug}",
                "dataset_id": "tesw-yqqr",
                "where": f"boroid={spec.code}",
                "filename": spec.reg_filename,
            },
            {
                "name": f"hpd_vacate_orders_{spec.slug}",
                "dataset_id": "tb8q-a3ar",
                "where": f"boro_short_name='{spec.pluto_code}'",
                "filename": spec.vac_filename,
            },
            {
                "name": f"dob_major_jobs_{spec.slug}",
                "dataset_id": "ic3t-wcy2",
                "where": f"borough='{spec.dob_jobs_upper}' AND job_type IN ('A1', 'DM', 'NB')",
                "filename": spec.dob_jobs_filename,
            },
        ]
        for ds in datasets:
            out_path = raw_dir / ds["filename"]
            if resume and out_path.is_file():
                try:
                    n_rows = parquet_row_count(out_path)
                    if n_rows > 0:
                        print(f"[RESUME] Reusing {out_path.name} ({n_rows:,} rows)", flush=True)
                        entries.append(
                            make_entry(
                                out_path,
                                raw_dir,
                                source=f"https://data.cityofnewyork.us/resource/{ds['dataset_id']}.csv",
                                row_count=n_rows,
                                metadata={"dataset_id": ds["dataset_id"], "where_clause": ds["where"], "actual_rows": n_rows},
                            )
                        )
                        continue
                except Exception:
                    pass

            meta = download_socrata_to_parquet(
                dataset_id=ds["dataset_id"],
                name=ds["name"],
                where_clause=ds["where"],
                out_parquet=out_path,
                timeout=timeout,
            )
            if int(meta["actual_rows"]) <= 0:
                raise RuntimeError(f"Zero rows returned for {ds['name']} ({ds['dataset_id']} where={ds['where']})")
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
            "scope": "v3_citywide_holdout",
            "holdout_boros": list(HOLDOUT_BOROS),
            "bronx_excluded": True,
            "cbl_source_sha256": shared_hashes["dob_cbl_2026.parquet"],
            "contacts_source_sha256": shared_hashes["hpd_contacts.parquet"],
            "v2_raw_manifest_sha256": sha256_file(v2_manifest_path),
            "replication_predictions_sha256": sha256_file(PREDICTIONS_PATH),
            "statute_classifier_sha256": sha256_file(CLASSIFIER_PATH),
        },
        spec_path=SPEC_PATH if SPEC_PATH.is_file() else None,
    )
    verify_manifest(manifest_path, base_dir=raw_dir)
    print(f"[OK] Verified {len(entries)} v3 citywide holdout raw artifacts in {manifest_path}", flush=True)
    return manifest_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest v3 citywide holdout snapshots (MN, BK, QN, SI).")
    parser.add_argument("--raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v3_citywide")
    parser.add_argument("--v2-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2-2026-12-11")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--timeout", type=float, default=600.0)
    args = parser.parse_args(argv)
    try:
        ingest_citywide_holdout(
            raw_dir=args.raw_dir.resolve(),
            v2_raw_dir=args.v2_raw_dir.resolve(),
            resume=args.resume,
            force=args.force,
            timeout=args.timeout,
        )
    except (ManifestVerificationError, Exception) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
