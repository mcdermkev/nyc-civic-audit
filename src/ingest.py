"""Immutable Socrata & DOB CBL 2026 downloader -> data/raw/<YYYY-MM-DD>/ Parquet + manifest.json."""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import duckdb
import httpx
import openpyxl
import pyarrow as pa
import pyarrow.parquet as pq

from src.boro import add_boro_argument, get_borough
from src.receipts import (
    ManifestVerificationError,
    make_entry,
    parquet_row_count,
    sha256_file,
    verify_manifest,
    write_manifest,
)

SOCRATA_BASE = "https://data.cityofnewyork.us/resource"
REPO_ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = REPO_ROOT / "EXPERIMENT_SPEC.md"


def _socrata_headers() -> dict[str, str]:
    headers = {"User-Agent": "nyc-civic-audit/0.1 (deterministic-audit)"}
    token = os.environ.get("SOCRATA_APP_TOKEN", "").strip()
    if token:
        headers["X-App-Token"] = token
    return headers


def _fetch_expected_count(client: httpx.Client, dataset_id: str, where_clause: str | None) -> int:
    params: dict[str, str] = {"$select": "count(*)"}
    if where_clause:
        params["$where"] = where_clause
    url = f"{SOCRATA_BASE}/{dataset_id}.json"
    resp = client.get(url, params=params, headers=_socrata_headers())
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        raise RuntimeError(f"Empty count response from {url}")
    val = next(iter(rows[0].values()))
    return int(val)


def _stream_csv_to_file(
    client: httpx.Client,
    url: str,
    params: dict[str, Any],
    dest_csv: Path,
    label: str,
) -> int:
    total_bytes = 0
    next_log_mb = 25
    with client.stream("GET", url, params=params, headers=_socrata_headers()) as resp:
        resp.raise_for_status()
        with dest_csv.open("wb") as handle:
            for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                handle.write(chunk)
                total_bytes += len(chunk)
                mb = total_bytes / (1024 * 1024)
                if mb >= next_log_mb:
                    print(f"  [{label}] downloaded {mb:.1f} MB...", flush=True)
                    next_log_mb += 25
    return total_bytes


def _csv_globs_to_parquet(csv_paths: list[Path], out_parquet: Path) -> int:
    posix_list = [p.resolve().as_posix() for p in csv_paths]
    out_posix = out_parquet.resolve().as_posix()
    con = duckdb.connect(":memory:")
    try:
        con.execute("SET preserve_insertion_order = false")
        files_sql = ", ".join(f"'{p}'" for p in posix_list)
        con.execute(
            f"""
            COPY (
                SELECT * FROM read_csv(
                    [{files_sql}],
                    header=true,
                    all_varchar=true,
                    strict_mode=false,
                    null_padding=true,
                    parallel=false,
                    quote='"',
                    escape='"',
                    max_line_size=10485760
                )
            ) TO '{out_posix}' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000)
            """
        )
    finally:
        con.close()
    return parquet_row_count(out_parquet)


def _download_keyset_hpd(
    client: httpx.Client,
    dataset_id: str,
    where_clause: str | None,
    tmp_dir: Path,
    chunk_size: int = 250_000,
) -> list[Path]:
    """Paginate HPD wvxf-dwi5 deterministically using numeric violationid keyset."""
    csv_files: list[Path] = []
    last_id = -1
    part = 0
    url = f"{SOCRATA_BASE}/{dataset_id}.csv"
    while True:
        part += 1
        id_pred = f"violationid > {last_id}"
        combined_where = f"({where_clause}) AND {id_pred}" if where_clause else id_pred
        params = {
            "$where": combined_where,
            "$order": "violationid ASC",
            "$limit": str(chunk_size),
        }
        chunk_csv = tmp_dir / f"part_{part:04d}.csv"
        _stream_csv_to_file(client, url, params, chunk_csv, f"{dataset_id} part {part}")

        con = duckdb.connect(":memory:")
        try:
            row = con.execute(
                f"""
                SELECT COUNT(*), MAX(TRY_CAST(violationid AS BIGINT))
                FROM read_csv('{chunk_csv.resolve().as_posix()}', header=true, all_varchar=true, strict_mode=false, null_padding=true, parallel=false, quote='"', escape='"')
                """
            ).fetchone()
        finally:
            con.close()

        n_rows = int(row[0] or 0)
        max_vid = row[1]
        if n_rows == 0:
            chunk_csv.unlink(missing_ok=True)
            break
        csv_files.append(chunk_csv)
        print(f"  [{dataset_id}] keyset part {part}: {n_rows:,} rows (max violationid={max_vid})", flush=True)
        if n_rows < chunk_size or max_vid is None:
            break
        last_id = int(max_vid)
    return csv_files


def _download_offset_chunks(
    client: httpx.Client,
    dataset_id: str,
    where_clause: str | None,
    tmp_dir: Path,
    chunk_size: int = 50_000,
) -> list[Path]:
    """Fallback deterministic offset pagination ordered by :id."""
    csv_files: list[Path] = []
    offset = 0
    part = 0
    url = f"{SOCRATA_BASE}/{dataset_id}.csv"
    while True:
        part += 1
        params: dict[str, str] = {
            "$order": ":id",
            "$limit": str(chunk_size),
            "$offset": str(offset),
        }
        if where_clause:
            params["$where"] = where_clause
        chunk_csv = tmp_dir / f"offset_{part:04d}.csv"
        _stream_csv_to_file(client, url, params, chunk_csv, f"{dataset_id} offset {offset}")

        con = duckdb.connect(":memory:")
        try:
            n_rows = int(
                con.execute(
                    f"SELECT COUNT(*) FROM read_csv('{chunk_csv.resolve().as_posix()}', header=true, all_varchar=true, strict_mode=false, null_padding=true, parallel=false, quote='\"', escape='\"')"
                ).fetchone()[0]
                or 0
            )
        finally:
            con.close()

        if n_rows == 0:
            chunk_csv.unlink(missing_ok=True)
            break
        csv_files.append(chunk_csv)
        print(f"  [{dataset_id}] offset part {part}: {n_rows:,} rows", flush=True)
        if n_rows < chunk_size:
            break
        offset += chunk_size
    return csv_files


def download_socrata_to_parquet(
    *,
    dataset_id: str,
    name: str,
    where_clause: str | None,
    out_parquet: Path,
    timeout: float,
) -> dict[str, Any]:
    """Download a Socrata table via streaming CSV -> ZSTD Parquet, verifying row count."""
    tmp_dir = out_parquet.parent / f".tmp_{name}"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    url = f"{SOCRATA_BASE}/{dataset_id}.csv"
    try:
        with httpx.Client(timeout=httpx.Timeout(timeout, connect=30.0), follow_redirects=True) as client:
            expected_count = _fetch_expected_count(client, dataset_id, where_clause)
            print(f"[{name}] Socrata {dataset_id} expected rows: {expected_count:,}", flush=True)

            limit = max(expected_count + 500_000, 5_000_000)
            params: dict[str, str] = {"$limit": str(limit)}
            if where_clause:
                params["$where"] = where_clause

            bulk_csv = tmp_dir / f"{name}.csv"
            actual_rows = 0
            try:
                _stream_csv_to_file(client, url, params, bulk_csv, name)
                actual_rows = _csv_globs_to_parquet([bulk_csv], out_parquet)
            except Exception as exc:
                print(f"[{name}] Bulk stream failed ({exc}); switching to paginated fallback...", flush=True)

            tolerance = max(50, int(0.001 * expected_count))
            if abs(actual_rows - expected_count) > tolerance:
                print(
                    f"[{name}] Bulk stream yielded {actual_rows:,} vs expected {expected_count:,}; "
                    "running paginated fallback...",
                    flush=True,
                )
                if dataset_id == "wvxf-dwi5":
                    chunks = _download_keyset_hpd(client, dataset_id, where_clause, tmp_dir)
                else:
                    chunks = _download_offset_chunks(client, dataset_id, where_clause, tmp_dir)
                if not chunks:
                    raise RuntimeError(f"Paginated fallback returned zero rows for {dataset_id}")
                actual_rows = _csv_globs_to_parquet(chunks, out_parquet)

            if abs(actual_rows - expected_count) > tolerance:
                raise RuntimeError(
                    f"Fail-closed row count mismatch for {dataset_id}: expected {expected_count:,}, got {actual_rows:,}"
                )

            print(f"[{name}] Wrote {out_parquet.name} ({actual_rows:,} rows)", flush=True)
            return {
                "dataset_id": dataset_id,
                "where_clause": where_clause,
                "expected_count": expected_count,
                "actual_rows": actual_rows,
                "source_url": url,
            }
    finally:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)


def _normalize_bbl_py(raw: Any) -> str | None:
    if raw is None:
        return None
    text = re.sub(r"\.0+$", "", str(raw).strip())
    digits = re.sub(r"[^0-9]", "", text)
    if len(digits) == 10 and digits[0] in "12345":
        return digits
    return None


def _normalize_bin_py(raw: Any) -> str | None:
    if raw is None:
        return None
    text = re.sub(r"\.0+$", "", str(raw).strip())
    digits = re.sub(r"[^0-9]", "", text)
    if len(digits) == 7 and digits[0] in "12345":
        return digits
    return None


def ingest_cbl_xlsx(xlsx_path: Path, out_parquet: Path) -> dict[str, Any]:
    """Ingest local DOB Sustainability Law CBL 2026 Excel file -> Parquet."""
    if not xlsx_path.is_file():
        raise FileNotFoundError(f"CBL Excel file not found: {xlsx_path}")

    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        chosen_sheet = None
        header_row_idx = None
        headers: list[str] = []

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            for r_idx, row in enumerate(ws.iter_rows(min_row=1, max_row=15, values_only=True)):
                vals = [str(v).strip() if v is not None else "" for v in row]
                joined = " | ".join(v.upper() for v in vals if v)
                if "BIN" in joined and ("BBL" in joined or "BLOCK" in joined):
                    chosen_sheet = ws
                    header_row_idx = r_idx + 1
                    headers = vals
                    break
            if chosen_sheet is not None:
                break

        if chosen_sheet is None or header_row_idx is None:
            raise RuntimeError(f"Could not locate CBL header row with BIN/BBL columns in {xlsx_path}")

        norm_headers: list[str] = []
        seen: dict[str, int] = {}
        for idx, h in enumerate(headers):
            slug = re.sub(r"[^a-z0-9]+", "_", h.lower()).strip("_") or f"col_{idx+1}"
            if slug in seen:
                seen[slug] += 1
                slug = f"{slug}_{seen[slug]}"
            else:
                seen[slug] = 1
            norm_headers.append(slug)

        bin_col_idx = next((i for i, h in enumerate(headers) if "BIN" in h.upper()), None)
        bbl_col_idx = next((i for i, h in enumerate(headers) if "BBL" in h.upper()), None)

        records: dict[str, list[str | None]] = {
            "bin_7": [],
            "bbl_10": [],
            "ll97_pathway_col_c": [],
            "ll97_pathway_col_d": [],
            "ll84_coverage_col_e": [],
            "ll84_coverage_col_f": [],
        }
        for col_name in norm_headers:
            records[f"raw_{col_name}"] = []

        row_count = 0
        for row in chosen_sheet.iter_rows(min_row=header_row_idx + 1, values_only=True):
            if not any(v is not None and str(v).strip() != "" for v in row):
                continue
            row_count += 1
            padded = list(row) + [None] * max(0, len(norm_headers) - len(row))
            raw_bin = padded[bin_col_idx] if bin_col_idx is not None else None
            raw_bbl = padded[bbl_col_idx] if bbl_col_idx is not None else None
            records["bin_7"].append(_normalize_bin_py(raw_bin))
            records["bbl_10"].append(_normalize_bbl_py(raw_bbl))
            records["ll97_pathway_col_c"].append(str(padded[2]).strip() if len(padded) > 2 and padded[2] is not None else None)
            records["ll97_pathway_col_d"].append(str(padded[3]).strip() if len(padded) > 3 and padded[3] is not None else None)
            records["ll84_coverage_col_e"].append(str(padded[4]).strip() if len(padded) > 4 and padded[4] is not None else None)
            records["ll84_coverage_col_f"].append(str(padded[5]).strip() if len(padded) > 5 and padded[5] is not None else None)
            for idx, col_name in enumerate(norm_headers):
                val = padded[idx]
                records[f"raw_{col_name}"].append(str(val).strip() if val is not None else None)

        table = pa.table({k: pa.array(v, type=pa.string()) for k, v in records.items()})
        pq.write_table(table, out_parquet, compression="zstd")
    finally:
        wb.close()

    return {
        "source_xlsx": str(xlsx_path.resolve()),
        "source_xlsx_sha256": sha256_file(xlsx_path),
        "sheet_name": chosen_sheet.title,
        "header_row": header_row_idx,
        "row_count": row_count,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Immutable NYC Open Data & CBL ingestion.")
    parser.add_argument(
        "--date",
        default=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
        help="Snapshot date folder under data/raw/ (YYYY-MM-DD)",
    )
    parser.add_argument("--raw-root", type=Path, default=REPO_ROOT / "data" / "raw")
    add_boro_argument(parser)
    parser.add_argument("--citywide", action="store_true", help="Download full citywide tables instead of borough pilot")
    parser.add_argument("--cbl-xlsx", type=Path, default=None, help="Optional path to DOB Sustainability Law CBL 2026 .xlsx")
    parser.add_argument("--skip-existing", action="store_true", help="Reuse verified existing raw snapshot if present")
    parser.add_argument("--force", action="store_true", help="Overwrite existing date snapshot")
    parser.add_argument("--timeout", type=float, default=600.0, help="HTTP timeout in seconds")

    args = parser.parse_args(argv)
    target_dir = (args.raw_root / args.date).resolve()
    manifest_path = target_dir / "manifest.json"
    boro_spec = get_borough(args.boro)
    scope = "citywide" if args.citywide else boro_spec.slug

    if manifest_path.exists() and args.skip_existing:
        try:
            payload = verify_manifest(manifest_path, base_dir=target_dir)
            print(f"[SKIP] Verified existing raw manifest at {manifest_path}")
            if args.cbl_xlsx is not None:
                existing_paths = {e["path"] for e in payload["entries"]}
                if "dob_cbl_2026.parquet" not in existing_paths:
                    cbl_out = target_dir / "dob_cbl_2026.parquet"
                    cbl_meta = ingest_cbl_xlsx(args.cbl_xlsx, cbl_out)
                    entries = list(payload["entries"])
                    entries.append(
                        make_entry(
                            cbl_out,
                            target_dir,
                            source=str(args.cbl_xlsx.resolve()),
                            metadata=cbl_meta,
                        )
                    )
                    write_manifest(
                        manifest_path,
                        entries,
                        run_metadata=payload.get("run_metadata"),
                        spec_path=SPEC_PATH if SPEC_PATH.is_file() else None,
                    )
                    verify_manifest(manifest_path, base_dir=target_dir)
                    print(f"[OK] Added dob_cbl_2026.parquet and re-verified {manifest_path}")
            return 0
        except ManifestVerificationError as exc:
            print(f"[FAIL] Existing manifest failed verification: {exc}", file=sys.stderr)
            return 1

    if target_dir.exists() and any(target_dir.iterdir()):
        if not args.force:
            print(
                f"[FAIL] Target directory {target_dir} already exists and is non-empty. "
                "Use --skip-existing to reuse or --force to overwrite.",
                file=sys.stderr,
            )
            return 1
        shutil.rmtree(target_dir)

    target_dir.mkdir(parents=True, exist_ok=True)

    datasets = [
        {
            "name": f"ll84_{scope}",
            "dataset_id": "5zyy-y8am",
            "where": None if args.citywide else boro_spec.ll84_socrata_where,
            "filename": f"ll84_{scope}.parquet",
        },
        {
            "name": f"hpd_{scope}",
            "dataset_id": "wvxf-dwi5",
            "where": None if args.citywide else f"boroid={boro_spec.code}",
            "filename": f"hpd_{scope}.parquet",
        },
        {
            "name": f"pluto_{scope}",
            "dataset_id": "64uk-42ks",
            "where": None if args.citywide else f"borough='{boro_spec.pluto_code}'",
            "filename": f"pluto_{scope}.parquet",
        },
    ]

    entries: list[dict[str, Any]] = []
    for ds in datasets:
        out_path = target_dir / ds["filename"]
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
                target_dir,
                source=meta["source_url"],
                row_count=meta["actual_rows"],
                metadata=meta,
            )
        )

    if args.cbl_xlsx is not None:
        cbl_out = target_dir / "dob_cbl_2026.parquet"
        cbl_meta = ingest_cbl_xlsx(args.cbl_xlsx, cbl_out)
        entries.append(
            make_entry(
                cbl_out,
                target_dir,
                source=str(args.cbl_xlsx.resolve()),
                row_count=cbl_meta["row_count"],
                metadata=cbl_meta,
            )
        )

    write_manifest(
        manifest_path,
        entries,
        run_metadata={
            "scope": scope,
            "snapshot_date": args.date,
            "socrata_base": SOCRATA_BASE,
        },
        spec_path=SPEC_PATH if SPEC_PATH.is_file() else None,
    )
    verify_manifest(manifest_path, base_dir=target_dir)
    print(f"[OK] Ingestion complete and verified: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
