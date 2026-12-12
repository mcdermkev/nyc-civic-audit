<#
.SYNOPSIS
    One-command deterministic v2.1b closing checks runner for nyc-civic-audit.
    Halts immediately on any non-zero exit code.
#>
[CmdletBinding()]
param(
    [string]$V1RawDir = 'data\raw\2026-12-11',
    [string]$V2RawDir = 'data\raw\v2-2026-12-11',
    [string]$V21RawDir = 'data\raw\v2_1-2026-12-11'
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

Invoke-Step '0. Sync uv & verify immutable v1/v2/v2.1 manifests' {
    uv sync
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    foreach ($m in @(
        (Join-Path $V1RawDir 'manifest.json'),
        'data\out\manifest.json',
        (Join-Path $V2RawDir 'manifest.json'),
        'data\out\v2\manifest.json',
        (Join-Path $V21RawDir 'manifest.json'),
        'data\out\v2_1\manifest.json'
    )) {
        uv run python -m src.receipts verify $m
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
}

Invoke-Step '1. Campus Jurisdiction Stratification (campus_profile_v2)' {
    uv run python -m src.campus_profile_v2 --v1-raw-dir $V1RawDir --v2-raw-dir $V2RawDir
}

Invoke-Step '2. Within-Owner Variance & Ops Cross-Owner Check (rt2c_variance_check)' {
    uv run python -m src.rt2c_variance_check
}

Invoke-Step '3. Finalize v2.1b Manifest & Closing Checks Report' {
    uv run python -m src.finalize_v2_1b --v1-raw-dir $V1RawDir --v2-raw-dir $V2RawDir --v2-1-raw-dir $V21RawDir
}

Invoke-Step '4. Run full pytest suite (v1 + v2 poison pills + v2.1 + v2.1b invariants)' {
    uv run pytest -v tests\test_invariants.py tests\test_poison_pills.py tests\test_v2_1_invariants.py tests\test_v2_1b_invariants.py
}

Write-Host '[DONE] All v2.1b closing checks and full pytest suite passed.' -ForegroundColor Green
