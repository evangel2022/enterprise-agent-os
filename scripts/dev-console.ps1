#!/usr/bin/env pwsh
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$consoleRoot = Join-Path $repoRoot "apps\console"

if (-not (Test-Path (Join-Path $repoRoot ".env"))) {
    throw "No .env found. Run 'pwsh -NoProfile -File scripts/bootstrap.ps1 -SkipInstall' first."
}

if (-not (Test-Path (Join-Path $repoRoot "node_modules"))) {
    throw "Dependencies are not installed. Run 'pnpm install --frozen-lockfile' first."
}

Write-Host "Starting Vite Console at http://127.0.0.1:5173..." -ForegroundColor Green
Push-Location $consoleRoot
try {
    pnpm exec vite --host 127.0.0.1 --port 5173
}
finally {
    Pop-Location
}
