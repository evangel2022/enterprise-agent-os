#!/usr/bin/env pwsh
# Starts the host API with an explicit environment allowlist.
# The launcher process may inherit the caller's environment; it clears that
# environment before it starts Uvicorn. It never prints secret values.
[CmdletBinding()]
param(
    [string]$EnvFile = "",
    [int]$Port = 8000,
    [string]$EnvironmentName = "",
    [string]$PostgresDb = "",
    [string]$OidcClockSkew = "",
    [string]$OidcJwksTtl = "",
    [string]$OidcCooldown = "",
    [switch]$Reload,
    [switch]$Probe
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$lib = Join-Path $PSScriptRoot "api-environment.ps1"
. $lib

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
if ([string]::IsNullOrWhiteSpace($EnvFile)) {
    $EnvFile = $script:ProtectedApiEnvFile
}
$overrides = @{}
if (-not [string]::IsNullOrWhiteSpace($EnvironmentName)) {
    $overrides["ENVIRONMENT"] = $EnvironmentName
}
if (-not [string]::IsNullOrWhiteSpace($PostgresDb)) {
    $overrides["POSTGRES_DB"] = $PostgresDb
}
if (-not [string]::IsNullOrWhiteSpace($OidcClockSkew)) {
    $overrides["OIDC_CLOCK_SKEW_SECONDS"] = $OidcClockSkew
}
if (-not [string]::IsNullOrWhiteSpace($OidcJwksTtl)) {
    $overrides["OIDC_JWKS_CACHE_TTL_SECONDS"] = $OidcJwksTtl
}
if (-not [string]::IsNullOrWhiteSpace($OidcCooldown)) {
    $overrides["OIDC_JWKS_REFRESH_COOLDOWN_SECONDS"] = $OidcCooldown
}

$apiEnvironment = New-ApiEnvironment -EnvFile $EnvFile -Overrides $overrides
$uv = (Get-Command uv -ErrorAction Stop).Source

# Clear inherited variables before starting Uvicorn. This is what makes the
# API process environment an allowlist rather than the parent shell's env.
Remove-Item Env:* -ErrorAction SilentlyContinue
foreach ($key in $apiEnvironment.Keys) {
    Set-Item -Path "Env:$key" -Value $apiEnvironment[$key]
}

if ($Probe) {
    Get-ChildItem Env: |
        Where-Object { $_.Name -match '^(APP_|OIDC_|POSTGRES_|REDIS_|OPA_|ENVIRONMENT|LOG_LEVEL|API_|READINESS_)' } |
        Select-Object -ExpandProperty Name |
        Sort-Object
    Write-Output "PROBE_ONLY=1"
    exit 0
}

$arguments = @(
    "run", "--directory", "backend", "uvicorn", "app.main:app",
    "--host", "127.0.0.1", "--port", "$Port"
)
if ($Reload) {
    $arguments += "--reload"
}
Push-Location $repoRoot
try {
    & $uv @arguments
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
