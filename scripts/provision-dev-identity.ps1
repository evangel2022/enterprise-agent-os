#!/usr/bin/env pwsh
[CmdletBinding()]
param(
    [string]$EnvFile = ".env",
    [string]$KeycloakUsername = "",
    [string]$TenantSlug = "dev-agent-tenant",
    [string]$TenantName = "Local Agent Registry Tenant",
    [ValidateSet("owner", "admin", "operator", "auditor", "viewer")]
    [string]$Role = "owner",
    [string]$Email = "",
    [string]$DisplayName = "Local Agent Registry Developer",
    [switch]$ConfirmProvisioning
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot

function Get-EnvValue {
    param([string]$Key)
    $line = Get-Content -LiteralPath (Join-Path $repoRoot $EnvFile) |
        Where-Object { $_ -match ("^\s*" + [regex]::Escape($Key) + "\s*=") } |
        Select-Object -First 1
    if ($null -eq $line) { throw "Missing .env key: $Key" }
    return (($line -split "=", 2)[1]).Trim()
}

try {
    $environment = Get-EnvValue -Key "ENVIRONMENT"
    $postgresDb = Get-EnvValue -Key "POSTGRES_DB"
    $issuer = Get-EnvValue -Key "OIDC_ISSUER_URL"
    $keycloakPort = Get-EnvValue -Key "KEYCLOAK_HTTP_PORT"
    $realm = Get-EnvValue -Key "KEYCLOAK_TEST_REALM"
    $keycloakBase = "http://localhost:$keycloakPort"

    if ($environment -notin @("development", "test")) {
        throw "Refusing: ENVIRONMENT=$environment is not development/test."
    }
    if (-not $ConfirmProvisioning) {
        throw "Refusing: pass -ConfirmProvisioning to create local dev identity data."
    }
    if ([string]::IsNullOrWhiteSpace($KeycloakUsername)) {
        $KeycloakUsername = Get-EnvValue -Key "KEYCLOAK_TEST_USER"
    }
    if ([string]::IsNullOrWhiteSpace($Email)) {
        $Email = "$KeycloakUsername-dev@example.invalid"
    }

    $python = Join-Path $repoRoot "backend\.venv\Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $python)) {
        throw "Backend virtualenv Python was not found."
    }

    Push-Location (Join-Path $repoRoot "backend")
    try {
        $migrationDb = (& $python -c "from app.core.config import get_migration_settings; print(get_migration_settings().postgres_db)" 2>$null).Trim()
        if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($migrationDb)) {
            throw "Could not read the protected migration database target."
        }
    }
    finally {
        Pop-Location
    }
    if ($migrationDb -ne $postgresDb) {
        throw "Refusing: .env database '$postgresDb' does not match protected target '$migrationDb'."
    }

    Write-Host "TARGET_ENVIRONMENT=$environment"
    Write-Host "TARGET_DATABASE=$postgresDb"
    Write-Host "TARGET_KEYCLOAK_REALM=$realm"
    Write-Host "TARGET_USER=$KeycloakUsername"
    Write-Host "TARGET_TENANT_SLUG=$TenantSlug"
    Write-Host "TARGET_TENANT_NAME=$TenantName"
    Write-Host "TARGET_ROLE=$Role"

    $adminUser = Get-EnvValue -Key "KEYCLOAK_ADMIN_USER"
    $adminPassword = Get-EnvValue -Key "KEYCLOAK_ADMIN_PASSWORD"
    $adminBody = @{
        grant_type = "password"
        client_id = "admin-cli"
        username = $adminUser
        password = $adminPassword
    }
    $adminToken = Invoke-RestMethod -Method Post `
        -Uri "$keycloakBase/realms/master/protocol/openid-connect/token" `
        -Body $adminBody -ContentType "application/x-www-form-urlencoded" -TimeoutSec 15
    if ([string]::IsNullOrWhiteSpace($adminToken.access_token)) {
        throw "Keycloak admin token was not issued."
    }

    $headers = @{ Authorization = "Bearer $($adminToken.access_token)" }
    $lookup = "$keycloakBase/admin/realms/$realm/users?username=$([uri]::EscapeDataString($KeycloakUsername))&exact=true"
    $users = @(Invoke-RestMethod -Method Get -Headers $headers -Uri $lookup -TimeoutSec 15)
    if ($users.Count -ne 1) {
        throw "Expected exactly one Keycloak user '$KeycloakUsername', found $($users.Count)."
    }
    $subject = $users[0].id
    if ([string]::IsNullOrWhiteSpace($subject)) {
        throw "Keycloak user has no subject ID."
    }
    if ($issuer -ne "$keycloakBase/realms/$realm") {
        throw "OIDC_ISSUER_URL does not match the target Keycloak realm."
    }

    $arguments = @(
        "-m", "app.services.dev_provisioning",
        "--environment", $environment,
        "--expected-issuer", $issuer,
        "--issuer", $issuer,
        "--subject", $subject,
        "--email", $Email,
        "--display-name", $DisplayName,
        "--tenant-slug", $TenantSlug,
        "--tenant-name", $TenantName,
        "--role", $Role,
        "--confirm"
    )

    Push-Location (Join-Path $repoRoot "backend")
    try {
        & $python @arguments
        $exitCode = $LASTEXITCODE
    }
    finally {
        Pop-Location
    }
    if ($exitCode -ne 0) {
        throw "Dev provisioning failed with exit code $exitCode."
    }
    Write-Host "PASS dev identity provisioning completed." -ForegroundColor Green
}
finally {
    Pop-Location
}
