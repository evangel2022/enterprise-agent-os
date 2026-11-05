#!/usr/bin/env pwsh
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot

try {
    if (-not (Test-Path (Join-Path $repoRoot ".env"))) {
        throw "No .env found. Run 'pwsh -NoProfile -File scripts/bootstrap.ps1 -SkipInstall' first."
    }

    Write-Host "Ensuring local dependencies are healthy..." -ForegroundColor Cyan
    docker compose up -d --wait postgres redis opa
    if ($LASTEXITCODE -ne 0) {
        throw "Docker dependencies did not become healthy."
    }

    Write-Host "Applying migrations..." -ForegroundColor Cyan
    uv run --directory backend alembic upgrade head
    if ($LASTEXITCODE -ne 0) {
        throw "Alembic migration failed."
    }

    Write-Host "Installing Chromium for Playwright..." -ForegroundColor Cyan
    pnpm --filter @eaos/console exec playwright install chromium
    if ($LASTEXITCODE -ne 0) {
        throw "Playwright browser installation failed."
    }

    Write-Host "Running Playwright E2E suite..." -ForegroundColor Green
    pnpm test:e2e
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
