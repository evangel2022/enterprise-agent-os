#!/usr/bin/env pwsh
[CmdletBinding()]
param(
    [switch]$SkipInstall
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot

function New-LocalSecret {
    $bytes = [byte[]]::new(32)
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    return [Convert]::ToBase64String($bytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
}

function Read-EnvLines {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) {
        return @()
    }
    return @(Get-Content -LiteralPath $Path)
}

function Set-EnvLine {
    param(
        [System.Collections.Generic.List[string]]$Lines,
        [string]$Key,
        [string]$Value
    )

    $pattern = "^\s*" + [regex]::Escape($Key) + "\s*="
    for ($index = 0; $index -lt $Lines.Count; $index++) {
        if ($Lines[$index] -match $pattern) {
            $Lines[$index] = "$Key=$Value"
            return
        }
    }
    $Lines.Add("$Key=$Value") | Out-Null
}

function Get-EnvValue {
    param(
        [System.Collections.Generic.List[string]]$Lines,
        [string]$Key
    )

    $pattern = "^\s*" + [regex]::Escape($Key) + "\s*=(.*)$"
    for ($index = 0; $index -lt $Lines.Count; $index++) {
        if ($Lines[$index] -match $pattern) {
            return $matches[1].Trim()
        }
    }
    return $null
}

$examplePath = Join-Path $repoRoot ".env.example"
$envPath = Join-Path $repoRoot ".env"
$secretKeys = @(
    "POSTGRES_PASSWORD",
    "APP_DB_PASSWORD",
    "KEYCLOAK_DB_PASSWORD",
    "KEYCLOAK_ADMIN_PASSWORD",
    "KEYCLOAK_TEST_USER_PASSWORD"
)
$defaultValues = [ordered]@{
    APP_DB_USER = "eaos_app"
    KEYCLOAK_HTTP_PORT = "8180"
    KEYCLOAK_DB_NAME = "keycloak"
    KEYCLOAK_DB_USER = "keycloak"
    KEYCLOAK_ADMIN_USER = "admin"
    KEYCLOAK_TEST_REALM = "enterprise-agent-os-test"
    KEYCLOAK_TEST_DIRECT_CLIENT = "enterprise-agent-os-test-direct"
    KEYCLOAK_TEST_USER = "test-owner"
}

try {
    Write-Host "Enterprise Agent OS — bootstrap" -ForegroundColor Cyan
    Write-Host "Repository: $repoRoot"

    foreach ($commandName in @("node", "pnpm", "uv")) {
        if (-not (Get-Command $commandName -ErrorAction SilentlyContinue)) {
            throw "Required command '$commandName' was not found on PATH."
        }
    }

    if (-not (Test-Path -LiteralPath $examplePath)) {
        throw ".env.example is missing; cannot create or update a local environment file."
    }

    $isNew = -not (Test-Path -LiteralPath $envPath)
    $sourceLines = if ($isNew) { Read-EnvLines -Path $examplePath } else { Read-EnvLines -Path $envPath }
    $lines = [System.Collections.Generic.List[string]]::new()
    foreach ($line in $sourceLines) {
        $lines.Add($line) | Out-Null
    }

    $generated = [System.Collections.Generic.List[string]]::new()
    foreach ($key in $secretKeys) {
        $existing = Get-EnvValue -Lines $lines -Key $key
        if ([string]::IsNullOrWhiteSpace($existing) -or $existing -eq "replace-with-a-local-secret") {
            Set-EnvLine -Lines $lines -Key $key -Value (New-LocalSecret)
            $generated.Add($key) | Out-Null
        }
    }

    foreach ($entry in $defaultValues.GetEnumerator()) {
        $existing = Get-EnvValue -Lines $lines -Key $entry.Key
        if ([string]::IsNullOrWhiteSpace($existing)) {
            Set-EnvLine -Lines $lines -Key $entry.Key -Value $entry.Value
        }
    }

    $utf8 = [System.Text.UTF8Encoding]::new($false)
    [System.IO.File]::WriteAllText($envPath, (($lines -join [Environment]::NewLine) + [Environment]::NewLine), $utf8)
    if ($isNew) {
        Write-Host "Created .env with generated local secrets." -ForegroundColor Green
    }
    elseif ($generated.Count -gt 0) {
        Write-Host "Updated .env additively; generated missing secrets: $($generated -join ', ')" -ForegroundColor Green
    }
    else {
        Write-Host ".env already contains all required Stage 2 keys; secrets were left unchanged." -ForegroundColor Yellow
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
    Write-Host "Bootstrap complete. Secrets are written only to ignored .env." -ForegroundColor Green
    Write-Host ""
    Write-Host "Next steps:"
    Write-Host "  pwsh -NoProfile -File scripts/migrate.ps1"
    Write-Host "  pwsh -NoProfile -File scripts/bootstrap-stage2.ps1"
    Write-Host "  pwsh -NoProfile -File scripts/dev-api.ps1"
    Write-Host "  pwsh -NoProfile -File scripts/dev-console.ps1"
    Write-Host ""
    Write-Host "Or run everything with containers:"
    Write-Host "  docker compose --profile app up -d --build"
}
finally {
    Pop-Location
}
