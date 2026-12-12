"""Immutable v2 raw downloader -> data/raw/v2-2026-12-11/ Parquet + manifest.json."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import duckdb
import httpx
import openpyxl
import pyarrow as pa
import pyarrow.parquet as pq

from src.boro import add_boro_argument, get_borough
from src.ingest import _normalize_bbl_py, _normalize_bin_py, download_socrata_to_parquet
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
PROTOCOL_PATH = REPO_ROOT / "RED_TEAM_PROTOCOL.md"
SOCRATA_BASE = "https://data.cityofnewyork.us/resource"
DEFAULT_CBL_URL = "https://www.nyc.gov/assets/buildings/excel/cbl26.xlsx"


def _socrata_headers() -> dict[str, str]:
    headers = {"User-Agent": "nyc-civic-audit/0.2 (deterministic-red-team)"}
    token = os.environ.get("SOCRATA_APP_TOKEN", "").strip()
    if token:
        headers["X-App-Token"] = token
    return headers


def _download_file(url: str, dest: Path, timeout: float) -> None:
    headers = {"User-Agent": "nyc-civic-audit/0.2 (deterministic-red-team)"}
    with httpx.Client(timeout=httpx.Timeout(timeout, connect=30.0), follow_redirects=True) as client:
        with client.stream("GET", url, headers=headers) as resp:
            resp.raise_for_status()
            with dest.open("wb") as handle:
                for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                    if chunk:
                        handle.write(chunk)


def ingest_cbl_with_inspection(
    *,
    cbl_xlsx: Path | None,
    v2_raw_dir: Path,
    v2_out_dir: Path,
    timeout: float,
    boro: int = 2,
) -> tuple[Path, dict[str, Any]]:
    """Acquire DOB CBL 2026 Excel (or fail with BLOCKED_MISSING_CBL) and convert to Parquet."""
    local_xlsx = v2_raw_dir / "cbl26.xlsx"
    source_desc = ""

    if cbl_xlsx is not None:
        if not cbl_xlsx.is_file():
            print(f"BLOCKED_MISSING_CBL: provided --cbl-xlsx does not exist: {cbl_xlsx}", file=sys.stderr)
            raise SystemExit(2)
        shutil.copy2(cbl_xlsx, local_xlsx)
        source_desc = str(cbl_xlsx.resolve())
    else:
        try:
            print(f"[cbl26] Downloading official DOB CBL 2026 from {DEFAULT_CBL_URL}...", flush=True)
            _download_file(DEFAULT_CBL_URL, local_xlsx, timeout=timeout)
            source_desc = DEFAULT_CBL_URL
        except Exception as exc:
            print(f"BLOCKED_MISSING_CBL: failed to fetch {DEFAULT_CBL_URL}: {exc}", file=sys.stderr)
            raise SystemExit(2) from exc

    out_parquet = v2_raw_dir / "dob_cbl_2026.parquet"
    wb = openpyxl.load_workbook(local_xlsx, read_only=True, data_only=True)
    try:
        chosen_sheet = None
        header_row_idx = None
        headers: list[str] = []

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            for r_idx, row in enumerate(ws.iter_rows(min_row=1, max_row=20, values_only=True)):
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
            print(f"BLOCKED_MISSING_CBL: could not locate BIN/BBL header row in {local_xlsx}", file=sys.stderr)
            raise SystemExit(2)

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

        bin_col_idx = next((i for i, h in enumerate(headers) if h.strip().upper() == "BIN" or "BIN" in h.upper()), None)
        bbl_col_idx = next((i for i, h in enumerate(headers) if h.strip().upper() == "BBL" or "BBL" in h.upper()), None)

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
        sheet_names = list(wb.sheetnames)
        chosen_title = chosen_sheet.title
    finally:
        wb.close()

    # Inspect Cols C-F distinct values for Bronx rows
    v2_out_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(":memory:")
    try:
        boro_spec = get_borough(boro)
        out_posix = out_parquet.resolve().as_posix()
        col_c = con.execute(
            f"SELECT ll97_pathway_col_c, COUNT(*) FROM read_parquet('{out_posix}') WHERE bin_7 LIKE '{boro_spec.bin_like}' GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
        col_d = con.execute(
            f"SELECT ll97_pathway_col_d, COUNT(*) FROM read_parquet('{out_posix}') WHERE bin_7 LIKE '{boro_spec.bin_like}' GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
        col_e = con.execute(
            f"SELECT ll84_coverage_col_e, COUNT(*) FROM read_parquet('{out_posix}') WHERE bin_7 LIKE '{boro_spec.bin_like}' GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
        col_f = con.execute(
            f"SELECT ll84_coverage_col_f, COUNT(*) FROM read_parquet('{out_posix}') WHERE bin_7 LIKE '{boro_spec.bin_like}' GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
    finally:
        con.close()

    inspect_payload = {
        "source": source_desc,
        "xlsx_sha256": sha256_file(local_xlsx),
        "sheet_names": sheet_names,
        "chosen_sheet": chosen_title,
        "header_row_idx": header_row_idx,
        "headers": headers,
        "total_rows": row_count,
        "bronx_col_c_distinct": [{"value": r[0], "count": r[1]} for r in col_c],
        "bronx_col_d_distinct": [{"value": r[0], "count": r[1]} for r in col_d],
        "bronx_col_e_distinct": [{"value": r[0], "count": r[1]} for r in col_e],
        "bronx_col_f_distinct": [{"value": r[0], "count": r[1]} for r in col_f],
    }
    (v2_out_dir / "cbl_schema_inspect.json").write_text(
        json.dumps(inspect_payload, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[cbl26] Wrote {out_parquet.name} ({row_count:,} rows, sheet='{chosen_title}')", flush=True)
    return out_parquet, {
        "source": source_desc,
        "xlsx_sha256": inspect_payload["xlsx_sha256"],
        "sheet_name": chosen_title,
        "header_row": header_row_idx,
        "row_count": row_count,
    }


def _download_keyset_generic(
    *,
    dataset_id: str,
    id_col: str,
    where_clause: str | None,
    out_parquet: Path,
    name: str,
    timeout: float,
    chunk_size: int = 250_000,
) -> dict[str, Any]:
    """Keyset-paginated Socrata CSV -> ZSTD Parquet with row count verification."""
    tmp_dir = out_parquet.parent / f".tmp_{name}"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    url = f"{SOCRATA_BASE}/{dataset_id}.csv"

    try:
        with httpx.Client(timeout=httpx.Timeout(timeout, connect=30.0), follow_redirects=True) as client:
            params_cnt: dict[str, str] = {"$select": "count(*)"}
            if where_clause:
                params_cnt["$where"] = where_clause
            r_cnt = client.get(f"{SOCRATA_BASE}/{dataset_id}.json", params=params_cnt, headers=_socrata_headers())
            r_cnt.raise_for_status()
            expected_count = int(next(iter(r_cnt.json()[0].values())))
            print(f"[{name}] Socrata {dataset_id} expected rows: {expected_count:,}", flush=True)

            csv_files: list[Path] = []
            last_id = -1
            part = 0
            while True:
                part += 1
                id_pred = f"{id_col} > {last_id}"
                combined_where = f"({where_clause}) AND {id_pred}" if where_clause else id_pred
                params = {
                    "$where": combined_where,
                    "$order": f"{id_col} ASC",
                    "$limit": str(chunk_size),
                }
                chunk_csv = tmp_dir / f"part_{part:04d}.csv"
                for attempt in range(3):
                    try:
                        with client.stream("GET", url, params=params, headers=_socrata_headers()) as resp:
                            resp.raise_for_status()
                            with chunk_csv.open("wb") as handle:
                                for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                                    if chunk:
                                        handle.write(chunk)
                        break
                    except Exception:
                        if attempt == 2:
                            raise
                        time.sleep(2**attempt)

                con = duckdb.connect(":memory:")
                try:
                    row = con.execute(
                        f"""
                        SELECT COUNT(*), MAX(TRY_CAST({id_col} AS BIGINT))
                        FROM read_csv('{chunk_csv.resolve().as_posix()}', header=true, all_varchar=true,
                                      strict_mode=false, null_padding=true, parallel=false, quote='"', escape='"')
                        """
                    ).fetchone()
                finally:
                    con.close()

                n_rows = int(row[0] or 0)
                max_id = row[1]
                if n_rows == 0:
                    chunk_csv.unlink(missing_ok=True)
                    break
                csv_files.append(chunk_csv)
                print(f"  [{name}] part {part}: {n_rows:,} rows (max {id_col}={max_id})", flush=True)
                if n_rows < chunk_size or max_id is None:
                    break
                last_id = int(max_id)

            con = duckdb.connect(":memory:")
            try:
                con.execute("SET preserve_insertion_order = false")
                files_sql = ", ".join(f"'{p.resolve().as_posix()}'" for p in csv_files)
                con.execute(
                    f"""
                    COPY (
                        SELECT * FROM read_csv(
                            [{files_sql}],
                            header=true, all_varchar=true, strict_mode=false,
                            null_padding=true, parallel=false, quote='"', escape='"',
                            max_line_size=10485760
                        )
                    ) TO '{out_parquet.resolve().as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000)
                    """
                )
            finally:
                con.close()

            actual_rows = parquet_row_count(out_parquet)
            tolerance = max(50, int(0.001 * expected_count))
            if abs(actual_rows - expected_count) > tolerance:
                raise RuntimeError(
                    f"Row count mismatch for {dataset_id}: expected {expected_count:,}, got {actual_rows:,}"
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


def _download_shard_worker(
    *,
    shard_idx: int,
    dataset_id: str,
    id_col: str,
    where_clause: str,
    lo_exclusive: int,
    hi_inclusive: int | None,
    tmp_dir: Path,
    timeout: float,
    chunk_size: int = 200_000,
) -> list[Path]:
    """Download one disjoint [lo_exclusive, hi_inclusive] range via keyset pagination."""
    url = f"{SOCRATA_BASE}/{dataset_id}.csv"
    csv_files: list[Path] = []
    last_id = lo_exclusive
    part = 0
    with httpx.Client(timeout=httpx.Timeout(timeout, connect=30.0), follow_redirects=True) as client:
        while True:
            part += 1
            if hi_inclusive is not None:
                pred = f"({where_clause}) AND {id_col} > {last_id} AND {id_col} <= {hi_inclusive}"
            else:
                pred = f"({where_clause}) AND {id_col} > {last_id}"
            params = {"$where": pred, "$order": f"{id_col} ASC", "$limit": str(chunk_size)}
            chunk_csv = tmp_dir / f"shard{shard_idx}_part_{part:04d}.csv"
            for attempt in range(4):
                try:
                    with client.stream("GET", url, params=params, headers=_socrata_headers()) as resp:
                        resp.raise_for_status()
                        with chunk_csv.open("wb") as handle:
                            for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                                if chunk:
                                    handle.write(chunk)
                    break
                except Exception as exc:
                    if attempt == 3:
                        raise RuntimeError(f"Shard {shard_idx} part {part} failed: {exc}") from exc
                    time.sleep(2 ** (attempt + 1))

            con = duckdb.connect(":memory:")
            try:
                row = con.execute(
                    f"""
                    SELECT COUNT(*), MAX(TRY_CAST({id_col} AS BIGINT))
                    FROM read_csv('{chunk_csv.resolve().as_posix()}', header=true, all_varchar=true,
                                  strict_mode=false, null_padding=true, parallel=false, quote='"', escape='"')
                    """
                ).fetchone()
            finally:
                con.close()

            n_rows = int(row[0] or 0)
            max_id = row[1]
            if n_rows == 0:
                chunk_csv.unlink(missing_ok=True)
                break
            csv_files.append(chunk_csv)
            print(f"  [complaints shard {shard_idx}] part {part}: {n_rows:,} rows (max={max_id})", flush=True)
            if n_rows < chunk_size or max_id is None:
                break
            last_id = int(max_id)
    return csv_files


def download_complaints_sharded(
    *,
    out_parquet: Path,
    timeout: float,
    n_shards: int = 4,
    boro: int = 2,
) -> dict[str, Any]:
    """Download borough HPD Complaints & Problems (ygpa-z7cr) using 4 disjoint problem_id shards."""
    boro_spec = get_borough(boro)
    dataset_id = "ygpa-z7cr"
    where_clause = f"borough='{boro_spec.name_upper}'"
    tmp_dir = out_parquet.parent / ".tmp_hpd_complaints"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    try:
        try:
            with httpx.Client(timeout=httpx.Timeout(60.0, connect=30.0), follow_redirects=True) as client:
                r_stats = client.get(
                    f"{SOCRATA_BASE}/{dataset_id}.json",
                    params={"$select": "count(*) as n, min(problem_id) as min_id, max(problem_id) as max_id", "$where": where_clause},
                    headers=_socrata_headers(),
                )
                r_stats.raise_for_status()
                info = r_stats.json()[0]
                expected_count: int | None = int(info["n"])
                min_id = int(float(info["min_id"]))
                max_id = int(float(info["max_id"]))
        except Exception as exc:
            print(
                f"[hpd_complaints_bronx] min/max/count aggregate timed out ({exc}); "
                "using sequential keyset pagination from problem_id > -1...",
                flush=True,
            )
            chunks = _download_shard_worker(
                shard_idx=1,
                dataset_id=dataset_id,
                id_col="problem_id",
                where_clause=where_clause,
                lo_exclusive=-1,
                hi_inclusive=None,
                tmp_dir=tmp_dir,
                timeout=timeout,
                chunk_size=250_000,
            )
            con = duckdb.connect(":memory:")
            try:
                con.execute("SET preserve_insertion_order = false")
                files_sql = ", ".join(f"'{p.resolve().as_posix()}'" for p in chunks)
                con.execute(
                    f"""
                    COPY (
                        SELECT * FROM read_csv(
                            [{files_sql}],
                            header=true, all_varchar=true, strict_mode=false,
                            null_padding=true, parallel=false, quote='"', escape='"',
                            max_line_size=10485760
                        )
                    ) TO '{out_parquet.resolve().as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000)
                    """
                )
                dup_check = con.execute(
                    f"SELECT COUNT(*), COUNT(DISTINCT problem_id) FROM read_parquet('{out_parquet.resolve().as_posix()}')"
                ).fetchone()
            finally:
                con.close()
            actual_rows = int(dup_check[0])
            distinct_pids = int(dup_check[1])
            if actual_rows != distinct_pids:
                raise RuntimeError(f"Duplicate problem_id in {out_parquet}: {actual_rows} vs {distinct_pids}")
            print(f"[hpd_complaints_bronx] Wrote {out_parquet.name} ({actual_rows:,} rows, 0 dups)", flush=True)
            return {
                "dataset_id": dataset_id,
                "where_clause": where_clause,
                "expected_count": actual_rows,
                "actual_rows": actual_rows,
                "source_url": f"{SOCRATA_BASE}/{dataset_id}.csv",
            }

        print(
            f"[hpd_complaints_bronx] expected={expected_count:,}, problem_id=[{min_id:,}, {max_id:,}], shards={n_shards}",
            flush=True,
        )

        step = (max_id - min_id + 1) // n_shards
        ranges: list[tuple[int, int | None]] = []
        lo = min_id - 1
        for i in range(n_shards):
            hi = (lo + step) if i < n_shards - 1 else None
            ranges.append((lo, hi))
            if hi is not None:
                lo = hi

        all_csvs: list[Path] = []
        with ThreadPoolExecutor(max_workers=n_shards) as pool:
            futs = [
                pool.submit(
                    _download_shard_worker,
                    shard_idx=idx + 1,
                    dataset_id=dataset_id,
                    id_col="problem_id",
                    where_clause=where_clause,
                    lo_exclusive=lo_v,
                    hi_inclusive=hi_v,
                    tmp_dir=tmp_dir,
                    timeout=timeout,
                )
                for idx, (lo_v, hi_v) in enumerate(ranges)
            ]
            for fut in as_completed(futs):
                all_csvs.extend(fut.result())

        all_csvs.sort()
        con = duckdb.connect(":memory:")
        try:
            con.execute("SET preserve_insertion_order = false")
            files_sql = ", ".join(f"'{p.resolve().as_posix()}'" for p in all_csvs)
            con.execute(
                f"""
                COPY (
                    SELECT * FROM read_csv(
                        [{files_sql}],
                        header=true, all_varchar=true, strict_mode=false,
                        null_padding=true, parallel=false, quote='"', escape='"',
                        max_line_size=10485760
                    )
                ) TO '{out_parquet.resolve().as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000)
                """
            )
            dup_check = con.execute(
                f"SELECT COUNT(*), COUNT(DISTINCT problem_id) FROM read_parquet('{out_parquet.resolve().as_posix()}')"
            ).fetchone()
        finally:
            con.close()

        actual_rows = int(dup_check[0])
        distinct_pids = int(dup_check[1])
        if actual_rows != distinct_pids:
            raise RuntimeError(
                f"Duplicate problem_id across shards in {out_parquet}: rows={actual_rows:,}, distinct={distinct_pids:,}"
            )
        tolerance = max(50, int(0.001 * expected_count))
        if abs(actual_rows - expected_count) > tolerance:
            raise RuntimeError(
                f"Row count mismatch for {dataset_id}: expected {expected_count:,}, got {actual_rows:,}"
            )
        print(f"[hpd_complaints_bronx] Wrote {out_parquet.name} ({actual_rows:,} rows, 0 shard dups)", flush=True)
        return {
            "dataset_id": dataset_id,
            "where_clause": where_clause,
            "expected_count": expected_count,
            "actual_rows": actual_rows,
            "source_url": f"{SOCRATA_BASE}/{dataset_id}.csv",
        }
    finally:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Immutable v2 raw data ingestion.")
    add_boro_argument(parser)
    parser.add_argument("--v2-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "v2-2026-12-11")
    parser.add_argument("--v1-raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "2026-12-11")
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    parser.add_argument("--cbl-xlsx", type=Path, default=None, help="Optional local DOB CBL 2026 .xlsx path")
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument("--resume", action="store_true", help="Reuse valid already-downloaded Parquets in v2_raw_dir")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--timeout", type=float, default=600.0)
    args = parser.parse_args(argv)

    v1_manifest_path = args.v1_raw_dir.resolve() / "manifest.json"
    verify_manifest(v1_manifest_path, base_dir=args.v1_raw_dir.resolve())
    v1_manifest_sha = sha256_file(v1_manifest_path)

    boro_spec = get_borough(args.boro)
    v2_raw_dir = args.v2_raw_dir.resolve()
    v2_manifest_path = v2_raw_dir / "manifest.json"
    if v2_manifest_path.is_file() and args.skip_existing:
        try:
            verify_manifest(v2_manifest_path, base_dir=v2_raw_dir)
            print(f"[SKIP] Verified existing v2 raw manifest at {v2_manifest_path}")
            return 0
        except ManifestVerificationError as exc:
            print(f"[FAIL] Existing v2 manifest failed verification: {exc}", file=sys.stderr)
            return 1

    if v2_raw_dir.exists() and any(v2_raw_dir.iterdir()) and not args.resume:
        if not args.force:
            print(
                f"[FAIL] {v2_raw_dir} already exists and is non-empty. Use --skip-existing, --resume, or --force.",
                file=sys.stderr,
            )
            return 1
        shutil.rmtree(v2_raw_dir)

    v2_raw_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []

    # 1. DOB CBL 2026
    cbl_parquet = v2_raw_dir / "dob_cbl_2026.parquet"
    if args.resume and cbl_parquet.is_file() and (v2_raw_dir / "cbl26.xlsx").is_file():
        cbl_rows = parquet_row_count(cbl_parquet)
        cbl_meta = {"source": DEFAULT_CBL_URL, "xlsx_sha256": sha256_file(v2_raw_dir / "cbl26.xlsx"), "row_count": cbl_rows}
        print(f"[RESUME] Reusing {cbl_parquet.name} ({cbl_rows:,} rows)", flush=True)
    else:
        cbl_parquet, cbl_meta = ingest_cbl_with_inspection(
            cbl_xlsx=args.cbl_xlsx,
            v2_raw_dir=v2_raw_dir,
            v2_out_dir=args.v2_out_dir.resolve(),
            timeout=args.timeout,
            boro=args.boro,
        )
    entries.append(
        make_entry(
            cbl_parquet,
            v2_raw_dir,
            source=cbl_meta["source"],
            row_count=cbl_meta["row_count"],
            metadata=cbl_meta,
        )
    )

    # 2. HPD Registrations (tesw-yqqr, boroid=boro)
    reg_parquet = v2_raw_dir / boro_spec.reg_filename
    if args.resume and reg_parquet.is_file():
        reg_rows = parquet_row_count(reg_parquet)
        reg_meta = {"dataset_id": "tesw-yqqr", "source_url": f"{SOCRATA_BASE}/tesw-yqqr.csv", "actual_rows": reg_rows}
        print(f"[RESUME] Reusing {reg_parquet.name} ({reg_rows:,} rows)", flush=True)
    else:
        reg_meta = download_socrata_to_parquet(
            dataset_id="tesw-yqqr",
            name=f"hpd_registrations_{boro_spec.slug}",
            where_clause=f"boroid={boro_spec.code}",
            out_parquet=reg_parquet,
            timeout=args.timeout,
        )
    entries.append(
        make_entry(reg_parquet, v2_raw_dir, source=reg_meta["source_url"], row_count=reg_meta["actual_rows"], metadata=reg_meta)
    )

    # 3. HPD Registration Contacts (feu5-w2e2)
    contacts_parquet = v2_raw_dir / "hpd_contacts.parquet"
    if args.resume and contacts_parquet.is_file():
        c_rows = parquet_row_count(contacts_parquet)
        contacts_meta = {"dataset_id": "feu5-w2e2", "source_url": f"{SOCRATA_BASE}/feu5-w2e2.csv", "actual_rows": c_rows}
        print(f"[RESUME] Reusing {contacts_parquet.name} ({c_rows:,} rows)", flush=True)
    else:
        contacts_meta = _download_keyset_generic(
            dataset_id="feu5-w2e2",
            id_col="registrationcontactid",
            where_clause=None,
            out_parquet=contacts_parquet,
            name="hpd_contacts",
            timeout=args.timeout,
        )
    entries.append(
        make_entry(
            contacts_parquet,
            v2_raw_dir,
            source=contacts_meta["source_url"],
            row_count=contacts_meta["actual_rows"],
            metadata=contacts_meta,
        )
    )

    # 4. HPD Complaints & Problems (ygpa-z7cr, 4-shard keyset)
    comp_parquet = v2_raw_dir / boro_spec.comp_filename
    if args.resume and comp_parquet.is_file():
        comp_rows = parquet_row_count(comp_parquet)
        comp_meta = {"dataset_id": "ygpa-z7cr", "source_url": f"{SOCRATA_BASE}/ygpa-z7cr.csv", "actual_rows": comp_rows}
        print(f"[RESUME] Reusing {comp_parquet.name} ({comp_rows:,} rows)", flush=True)
    else:
        comp_meta = download_complaints_sharded(out_parquet=comp_parquet, timeout=args.timeout, n_shards=4, boro=args.boro)
    entries.append(
        make_entry(
            comp_parquet,
            v2_raw_dir,
            source=comp_meta["source_url"],
            row_count=comp_meta["actual_rows"],
            metadata=comp_meta,
        )
    )

    write_manifest(
        v2_manifest_path,
        entries,
        run_metadata={
            "scope": f"{boro_spec.slug}_v2_red_team",
            "v1_raw_dir": str(args.v1_raw_dir.resolve()),
            "v1_raw_manifest_sha256": v1_manifest_sha,
            "red_team_protocol_sha256": sha256_file(PROTOCOL_PATH) if PROTOCOL_PATH.is_file() else None,
        },
        spec_path=SPEC_PATH if SPEC_PATH.is_file() else None,
    )
    verify_manifest(v2_manifest_path, base_dir=v2_raw_dir)
    print(f"[OK] v2 raw ingestion complete and verified: {v2_manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
