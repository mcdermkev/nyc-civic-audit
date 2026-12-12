<#
.SYNOPSIS
    One-command deterministic v2.1 micro-audits runner for nyc-civic-audit.
    Halts immediately on any non-zero exit code.
#>
[CmdletBinding()]
param(
    [string]$V1RawDir = 'data\raw\2026-12-11',
    [string]$V2RawDir = 'data\raw\v2-2026-12-11',
    [string]$V21RawDir = 'data\raw\v2_1-2026-12-11',
    [switch]$SkipExisting
)

$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoRoot

function Invoke-Step {
    param([string]$Label, [scriptblock]$Cmd)
    Write-Host "=== $Label ===" -ForegroundColor Cyan
    & $Cmd
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[HALT] Step '$Label' failed with exit code $LASTEXITCODE" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

Invoke-Step '0. Sync uv & verify immutable v1/v2 manifests' {
    uv sync
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    uv run python -m src.receipts verify (Join-Path $V1RawDir 'manifest.json')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    uv run python -m src.receipts verify 'data\out\manifest.json'
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    uv run python -m src.receipts verify (Join-Path $V2RawDir 'manifest.json')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    uv run python -m src.receipts verify 'data\out\v2\manifest.json'
}

Invoke-Step '1. Ingest v2.1 raw datasets (HPD Vacate Orders + DOB Major Jobs)' {
    $ingestArgs = @('run', 'python', '-m', 'src.ingest_v2_1', '--v1-raw-dir', $V1RawDir, '--v2-raw-dir', $V2RawDir, '--v2-1-raw-dir', $V21RawDir)
    if ($SkipExisting) { $ingestArgs += '--skip-existing' }
    uv @ingestArgs
}

Invoke-Step '2. RT-2b Within-Owner & Within-Ops Conditional Poisson FE (QML)' {
    uv run python -m src.rt2b_within_owner_fe
}

Invoke-Step '3. RT-1b Non-Filer Delinquency Verification' {
    uv run python -m src.rt1b_nonfiler_verify --v1-raw-dir $V1RawDir --v2-raw-dir $V2RawDir --v2-1-raw-dir $V21RawDir
}

Invoke-Step '4. RT-3b Electric Metering Subset & Non-Thermal Decomposition' {
    uv run python -m src.rt3b_electric_subset --v1-raw-dir $V1RawDir
}

Invoke-Step '5. Campus-Tier Profile (Zero Double-Counting Lock)' {
    uv run python -m src.campus_profile --v1-raw-dir $V1RawDir --v2-raw-dir $V2RawDir
}

Invoke-Step '6. Finalize v2.1 Manifest & Synthesis Report' {
    uv run python -m src.finalize_v2_1 --v1-raw-dir $V1RawDir --v2-raw-dir $V2RawDir --v2-1-raw-dir $V21RawDir
}

Invoke-Step '7. Run full pytest suite (v1 + v2 poison pills + v2.1 invariants)' {
    uv run pytest -v tests\test_invariants.py tests\test_poison_pills.py tests\test_v2_1_invariants.py
}

Write-Host '[DONE] All v2.1 micro-audits and full pytest suite passed.' -ForegroundColor Green
