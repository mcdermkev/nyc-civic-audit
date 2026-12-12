<#
.SYNOPSIS
    One-command deterministic Bronx pilot runner for nyc-civic-audit.
    Halts immediately on any non-zero exit code.
#>
[CmdletBinding()]
param(
    [string]$Date = (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd'),
    [string]$CblXlsx = '',
    [switch]$SkipExisting,
    [switch]$Force,
    [switch]$Citywide,
    [int]$Year = 0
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

Invoke-Step '0. Sync uv environment' {
    uv sync
}

Invoke-Step '1. Ingest raw NYC Open Data -> Parquet + manifest.json' {
    $ingestArgs = @('run', 'python', '-m', 'src.ingest', '--date', $Date)
    if ($SkipExisting) { $ingestArgs += '--skip-existing' }
    if ($Force) { $ingestArgs += '--force' }
    if ($Citywide) { $ingestArgs += '--citywide' }
    if ($CblXlsx -ne '') { $ingestArgs += @('--cbl-xlsx', $CblXlsx) }
    uv @ingestArgs
}

Invoke-Step '2. Step 0 raw reconnaissance profile' {
    uv run python -m src.profile_raw --raw-dir (Join-Path $RepoRoot "data\raw\$Date")
}

Invoke-Step '3. Build deterministic DuckDB audit + statistics' {
    $buildArgs = @('run', 'python', '-m', 'src.build_audit', '--raw-dir', (Join-Path $RepoRoot "data\raw\$Date"))
    if ($Year -gt 0) { $buildArgs += @('--year', "$Year") }
    uv @buildArgs
}

Invoke-Step '4. Run fail-closed pytest invariants' {
    uv run pytest -v
}

Write-Host '[DONE] All Bronx pilot steps and fail-closed invariants passed.' -ForegroundColor Green
