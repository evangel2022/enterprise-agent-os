#!/usr/bin/env pwsh
[CmdletBinding()]
param(
    [switch]$SkipDependencies
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot

try {
    if (-not (Test-Path (Join-Path $repoRoot ".env"))) {
        throw "No .env found. Run 'pwsh -NoProfile -File scripts/bootstrap.ps1 -SkipInstall' first."
    }

    if (-not $SkipDependencies) {
        docker info | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "Docker is not running. Start Docker Desktop, then retry."
        }

        Write-Host "Starting PostgreSQL, Redis, and OPA..." -ForegroundColor Cyan
        docker compose up -d --wait postgres redis opa
        if ($LASTEXITCODE -ne 0) {
            throw "docker compose failed to start local dependencies."
        }
    }

    Write-Host "Applying database migrations through the bootstrap role..." -ForegroundColor Cyan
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
        Write-Host "API runtime credential: $env:POSTGRES_USER (secret not printed)." -ForegroundColor Cyan
    }

    Write-Host "Starting FastAPI at http://127.0.0.1:8000 (docs at /docs)..." -ForegroundColor Green
    uv run --directory backend uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
}
finally {
    Pop-Location
}
