"""Fail-closed SHA-256 receipt writer and verifier for raw and output artifacts."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq


class ManifestVerificationError(RuntimeError):
    """Raised when a manifest or any referenced artifact fails integrity checks."""


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format ending with Z."""
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute lowercase hexadecimal SHA-256 digest of a file via streaming reads."""
    if not path.is_file():
        raise ManifestVerificationError(f"Cannot hash missing file: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def parquet_row_count(path: Path) -> int:
    """Read row count from Parquet footer metadata without loading table data."""
    if not path.is_file():
        raise ManifestVerificationError(f"Cannot read Parquet metadata for missing file: {path}")
    try:
        return int(pq.read_metadata(path).num_rows)
    except Exception as exc:  # pragma: no cover - defensive
        raise ManifestVerificationError(f"Corrupt Parquet file {path}: {exc}") from exc


def make_entry(
    path: Path,
    base_dir: Path,
    source: str,
    row_count: int | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a manifest entry dict for an artifact under base_dir."""
    resolved_path = path.resolve()
    resolved_base = base_dir.resolve()
    if not resolved_path.is_file():
        raise ManifestVerificationError(f"Artifact does not exist: {resolved_path}")

    try:
        rel_path = resolved_path.relative_to(resolved_base).as_posix()
    except ValueError:
        rel_path = resolved_path.name

    detected_rows = row_count
    if detected_rows is None and resolved_path.suffix.lower() == ".parquet":
        detected_rows = parquet_row_count(resolved_path)

    entry: dict[str, Any] = {
        "path": rel_path,
        "sha256": sha256_file(resolved_path),
        "size_bytes": resolved_path.stat().st_size,
        "row_count": detected_rows,
        "source": source,
        "utc_timestamp": utc_now_iso(),
    }
    if metadata:
        entry["metadata"] = metadata
    return entry


def write_manifest(
    manifest_path: Path,
    entries: list[dict[str, Any]],
    run_metadata: dict[str, Any] | None = None,
    spec_path: Path | None = None,
) -> Path:
    """Write deterministic sorted-key UTF-8 manifest JSON."""
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "generated_utc": utc_now_iso(),
        "entries": sorted(entries, key=lambda item: str(item.get("path", ""))),
    }
    if spec_path is not None:
        if not spec_path.is_file():
            raise ManifestVerificationError(f"Spec file missing for manifest receipt: {spec_path}")
        payload["spec_path"] = spec_path.name
        payload["spec_sha256"] = sha256_file(spec_path)
    if run_metadata:
        payload["run_metadata"] = run_metadata

    manifest_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest_path


def verify_manifest(
    manifest_path: Path,
    base_dir: Path | None = None,
    check_parquet_rows: bool = True,
) -> dict[str, Any]:
    """Fail-closed verification of manifest.json and every listed artifact."""
    if not manifest_path.is_file():
        raise ManifestVerificationError(f"Missing manifest: {manifest_path}")

    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ManifestVerificationError(f"Invalid JSON in manifest {manifest_path}: {exc}") from exc

    entries = payload.get("entries")
    if not isinstance(entries, list) or not entries:
        raise ManifestVerificationError(f"Manifest {manifest_path} has no entries")

    root = (base_dir or manifest_path.parent).resolve()

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ManifestVerificationError(f"Manifest entry {idx} is not an object")
        rel_path = entry.get("path")
        expected_sha = entry.get("sha256")
        expected_size = entry.get("size_bytes")
        expected_rows = entry.get("row_count")

        if not rel_path or not expected_sha:
            raise ManifestVerificationError(f"Manifest entry {idx} missing path or sha256")

        target = (root / rel_path).resolve()
        if not target.is_file():
            raise ManifestVerificationError(f"Missing artifact listed in manifest: {target}")

        actual_size = target.stat().st_size
        if expected_size is not None and actual_size != int(expected_size):
            raise ManifestVerificationError(
                f"Size mismatch for {rel_path}: expected {expected_size}, got {actual_size}"
            )

        actual_sha = sha256_file(target)
        if actual_sha != expected_sha:
            raise ManifestVerificationError(
                f"SHA-256 mismatch for {rel_path}: expected {expected_sha}, got {actual_sha}"
            )

        if check_parquet_rows and target.suffix.lower() == ".parquet" and expected_rows is not None:
            actual_rows = parquet_row_count(target)
            if actual_rows != int(expected_rows):
                raise ManifestVerificationError(
                    f"Parquet row_count mismatch for {rel_path}: expected {expected_rows}, got {actual_rows}"
                )

    return payload


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint: python -m src.receipts verify <manifest_path>."""
    parser = argparse.ArgumentParser(description="Verify manifest.json SHA-256 receipts.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    verify_cmd = subparsers.add_parser("verify", help="Verify a manifest.json file.")
    verify_cmd.add_argument("manifest_path", type=Path, help="Path to manifest.json")
    verify_cmd.add_argument("--base-dir", type=Path, default=None, help="Optional base directory override")

    args = parser.parse_args(argv)
    if args.command == "verify":
        try:
            payload = verify_manifest(args.manifest_path, base_dir=args.base_dir)
        except ManifestVerificationError as exc:
            print(f"[FAIL] {exc}", file=sys.stderr)
            return 1
        print(f"[OK] Verified {len(payload['entries'])} artifacts in {args.manifest_path}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
