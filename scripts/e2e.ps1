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

    Write-Host "Applying migrations through the bootstrap role..." -ForegroundColor Cyan
    & (Join-Path $PSScriptRoot "migrate.ps1")
    if ($LASTEXITCODE -ne 0) {
        throw "Alembic migration failed."
    }

    $envLines = Get-Content -LiteralPath (Join-Path $repoRoot ".env")
    $appUserLine = $envLines | Where-Object { $_ -match '^APP_DB_USER=' } | Select-Object -First 1
    $appPasswordLine = $envLines | Where-Object { $_ -match '^APP_DB_PASSWORD=' } | Select-Object -First 1
    if ($appUserLine -and $appPasswordLine) {
        $env:POSTGRES_USER = ($appUserLine -split "=", 2)[1].Trim()
        $env:POSTGRES_PASSWORD = ($appPasswordLine -split "=", 2)[1].Trim()
    }

    if ([string]::IsNullOrWhiteSpace($env:PLAYWRIGHT_AUTH_TOKEN)) {
        throw (
            "Stage 3 Playwright requires PLAYWRIGHT_AUTH_TOKEN from a real test-realm token. " +
            "Use scripts/verify-oidc-api.ps1 for API auth checks; set the token only in the test " +
            "process environment. Do not persist it in the repository."
        )
    }

    Write-Host "Installing Chromium for Playwright..." -ForegroundColor Cyan
    pnpm --filter @eaos/console exec playwright install chromium
    if ($LASTEXITCODE -ne 0) {
        throw "Playwright browser installation failed."
    }

    Write-Host "Running authenticated Playwright behavior suite..." -ForegroundColor Green
    pnpm --filter @eaos/console exec playwright test e2e/console.spec.ts --reporter=list
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
