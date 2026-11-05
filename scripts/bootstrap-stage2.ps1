#!/usr/bin/env pwsh
[CmdletBinding()]
param(
    [switch]$SkipMigration
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot

function Get-EnvValue {
    param([string]$Key)
    $line = Get-Content -LiteralPath (Join-Path $repoRoot ".env") |
        Where-Object { $_ -match ("^\s*" + [regex]::Escape($Key) + "\s*=") } |
        Select-Object -First 1
    if ($null -eq $line) {
        return $null
    }
    return (($line -split "=", 2)[1]).Trim()
}

try {
    foreach ($commandName in @("docker", "uv")) {
        if (-not (Get-Command $commandName -ErrorAction SilentlyContinue)) {
            throw "Required command '$commandName' was not found on PATH."
        }
    }

    if (-not (Test-Path -LiteralPath (Join-Path $repoRoot ".env"))) {
        throw "No .env found. Run scripts/bootstrap.ps1 -SkipInstall first."
    }

    Write-Host "Ensuring PostgreSQL is healthy..." -ForegroundColor Cyan
    docker compose up -d --wait postgres
    if ($LASTEXITCODE -ne 0) {
        throw "PostgreSQL did not become healthy."
    }

    if (-not $SkipMigration) {
        & (Join-Path $PSScriptRoot "migrate.ps1")
        if ($LASTEXITCODE -ne 0) {
            throw "Migration step failed."
        }
    }

    $appPassword = Get-EnvValue -Key "APP_DB_PASSWORD"
    if ([string]::IsNullOrWhiteSpace($appPassword)) {
        throw "APP_DB_PASSWORD is missing from .env; run scripts/bootstrap.ps1 -SkipInstall."
    }

    Write-Host "Applying idempotent eaos_app role and column grants as eaos..." -ForegroundColor Cyan
    $sqlPath = Join-Path $repoRoot "infrastructure/postgres/roles/eaos_app.sql"
    $sql = Get-Content -LiteralPath $sqlPath -Raw
    $sql | docker compose exec -T -e "EAOS_APP_PASSWORD=$appPassword" postgres `
        psql -U eaos -d enterprise_agent_os -v ON_ERROR_STOP=1 -f -
    if ($LASTEXITCODE -ne 0) {
        throw "Role/grant bootstrap failed with exit code $LASTEXITCODE."
    }

    Write-Host "eaos_app role and users column grants applied. No secret was printed." -ForegroundColor Green
}
finally {
    Pop-Location
}
