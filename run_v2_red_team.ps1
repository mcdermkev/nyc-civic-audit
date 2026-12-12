<#
.SYNOPSIS
    One-command deterministic v2 Red-Team Protocol runner for nyc-civic-audit.
    Halts immediately on any non-zero exit code.
#>
[CmdletBinding()]
param(
    [string]$V1RawDir = 'data\raw\2026-12-11',
    [string]$V2RawDir = 'data\raw\v2-2026-12-11',
    [string]$CblXlsx = '',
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

Invoke-Step '0. Sync uv & verify immutable v1 manifests' {
    uv sync
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    uv run python -m src.receipts verify (Join-Path $V1RawDir 'manifest.json')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    uv run python -m src.receipts verify 'data\out\manifest.json'
}

Invoke-Step '1. Ingest v2 raw datasets (CBL 2026, HPD Registrations/Contacts/Complaints)' {
    $ingestArgs = @('run', 'python', '-m', 'src.ingest_v2', '--v1-raw-dir', $V1RawDir, '--v2-raw-dir', $V2RawDir)
    if ($SkipExisting) { $ingestArgs += '--skip-existing' }
    if ($CblXlsx -ne '') { $ingestArgs += @('--cbl-xlsx', $CblXlsx) }
    uv @ingestArgs
}

Invoke-Step '2. v1 Mystery Forensics' {
    uv run python -m src.audit_v1_mysteries --v1-raw-dir $V1RawDir
}

Invoke-Step '3. Zero-LLM HMC Statute Classifier & 150-row Blind Gold Set' {
    uv run python -m src.statute_classifier --v1-raw-dir $V1RawDir
}

Invoke-Step '4. RT-1 Selection Bias (CBL Non-Filers & Complaint Yield)' {
    uv run python -m src.rt1_selection --v1-raw-dir $V1RawDir --v2-raw-dir $V2RawDir
}

Invoke-Step '5. RT-2 Portfolio Clustering & Negative Binomial GLM' {
    uv run python -m src.rt2_portfolio_glm --v1-raw-dir $V1RawDir --v2-raw-dir $V2RawDir
}

Invoke-Step '6. RT-3 Physics Falsification (GFA, Thermal Split, Oil Sawtooth, Prospective)' {
    uv run python -m src.rt3_physics --v1-raw-dir $V1RawDir --v2-raw-dir $V2RawDir
}

Invoke-Step '7. RT-5 Finalize v2 Manifest & RED_TEAM_REPORT.md' {
    uv run python -m src.finalize_v2_manifest --v1-raw-dir $V1RawDir --v2-raw-dir $V2RawDir
}

Invoke-Step '8. Run fail-closed v1 invariants & v2 poison-pill suite' {
    uv run pytest -v tests\test_invariants.py tests\test_poison_pills.py
}

Write-Host '[DONE] All v2 Red-Team Protocol steps and tests passed.' -ForegroundColor Green
