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

    Write-Host "Applying Alembic migrations..." -ForegroundColor Cyan
    uv run --directory backend alembic upgrade head
    if ($LASTEXITCODE -ne 0) {
        throw "Alembic migration failed."
    }

    Write-Host "Starting FastAPI at http://127.0.0.1:8000 (docs at /docs)..." -ForegroundColor Green
    uv run --directory backend uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
}
finally {
    Pop-Location
}
