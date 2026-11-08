#!/usr/bin/env pwsh
[CmdletBinding()]
param(
    [switch]$SkipDependencies
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot
. (Join-Path $PSScriptRoot "lib\api-environment.ps1")

try {
    if (-not (Test-Path $script:ProtectedApiEnvFile)) {
        throw "Protected api.env not found. Run 'pwsh -NoProfile -File scripts/bootstrap.ps1 -SkipInstall' first."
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

    Write-Host "Starting FastAPI at http://127.0.0.1:8000 (docs at /docs)..." -ForegroundColor Green
    Start-ApiProcess -RepoRoot $repoRoot -Port 8000 -Wait -Reload
}
finally {
    Pop-Location
}
