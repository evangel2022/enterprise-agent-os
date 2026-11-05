#!/usr/bin/env pwsh
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot

try {
    Write-Host "Running Prettier, ESLint, TypeScript, Vitest, and production build..." -ForegroundColor Cyan
    pnpm format:check
    if ($LASTEXITCODE -ne 0) { throw "Prettier check failed." }
    pnpm lint
    if ($LASTEXITCODE -ne 0) { throw "Frontend lint failed." }
    pnpm typecheck
    if ($LASTEXITCODE -ne 0) { throw "TypeScript type-check failed." }
    pnpm test
    if ($LASTEXITCODE -ne 0) { throw "Vitest failed." }
    pnpm build
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed." }

    Write-Host "Running Ruff and pytest..." -ForegroundColor Cyan
    uv run --directory backend ruff check .
    if ($LASTEXITCODE -ne 0) { throw "Ruff lint failed." }
    uv run --directory backend ruff format --check .
    if ($LASTEXITCODE -ne 0) { throw "Ruff format check failed." }
    uv run --directory backend pytest
    if ($LASTEXITCODE -ne 0) { throw "pytest failed." }

    Write-Host "All non-E2E quality gates passed." -ForegroundColor Green
}
finally {
    Pop-Location
}
