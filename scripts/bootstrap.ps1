#!/usr/bin/env pwsh
[CmdletBinding()]
param(
    [switch]$SkipInstall
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot

try {
    Write-Host "Enterprise Agent OS — Phase 1-A bootstrap" -ForegroundColor Cyan
    Write-Host "Repository: $repoRoot"

    foreach ($commandName in @("node", "pnpm", "uv")) {
        if (-not (Get-Command $commandName -ErrorAction SilentlyContinue)) {
            throw "Required command '$commandName' was not found on PATH."
        }
    }

    $envFile = Join-Path $repoRoot ".env"
    $envExample = Join-Path $repoRoot ".env.example"

    if (-not (Test-Path $envFile)) {
        if (-not (Test-Path $envExample)) {
            throw ".env.example is missing; cannot create a local environment file."
        }

        $bytes = [byte[]]::new(32)
        [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
        $password = [Convert]::ToBase64String($bytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
        $contents = Get-Content -LiteralPath $envExample -Raw
        $contents = $contents.Replace("replace-with-a-local-secret", $password)
        [System.IO.File]::WriteAllText($envFile, $contents, [System.Text.UTF8Encoding]::new($false))
        Write-Host "Created .env with a generated local database password (not printed)." -ForegroundColor Green
    }
    else {
        Write-Host ".env already exists; leaving it unchanged." -ForegroundColor Yellow
    }

    if (-not $SkipInstall) {
        Write-Host "Installing JavaScript workspace dependencies..." -ForegroundColor Cyan
        pnpm install --frozen-lockfile
        if ($LASTEXITCODE -ne 0) {
            throw "pnpm install failed with exit code $LASTEXITCODE."
        }

        Write-Host "Installing Python 3.12 environment from the uv lockfile..." -ForegroundColor Cyan
        uv sync --directory backend --frozen
        if ($LASTEXITCODE -ne 0) {
            throw "uv sync failed with exit code $LASTEXITCODE."
        }
    }

    Write-Host ""
    Write-Host "Bootstrap complete." -ForegroundColor Green
    Write-Host ""
    Write-Host "Next steps (two terminals):"
    Write-Host "  pwsh -NoProfile -File scripts/dev-api.ps1"
    Write-Host "  pwsh -NoProfile -File scripts/dev-console.ps1"
    Write-Host ""
    Write-Host "Or run everything with containers:"
    Write-Host "  docker compose --profile app up -d --build"
}
finally {
    Pop-Location
}
