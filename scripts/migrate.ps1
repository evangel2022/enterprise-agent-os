#!/usr/bin/env pwsh
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot

try {
    if (-not (Test-Path -LiteralPath (Join-Path $repoRoot ".env"))) {
        throw "No .env found. Run scripts/bootstrap.ps1 -SkipInstall first."
    }

    Write-Host "Applying database migrations as the bootstrap/migration role..." -ForegroundColor Cyan
    uv run --directory backend alembic upgrade head
    if ($LASTEXITCODE -ne 0) {
        throw "Alembic upgrade failed with exit code $LASTEXITCODE."
    }
    Write-Host "Migrations complete; the API runtime never runs Alembic." -ForegroundColor Green
}
finally {
    Pop-Location
}
