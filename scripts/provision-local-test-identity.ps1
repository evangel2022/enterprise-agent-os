#!/usr/bin/env pwsh
[CmdletBinding()]
param(
    [string]$EnvFile = ".env",
    [string]$KeycloakUsername = "",
    [string]$Email = "",
    [string]$DisplayName = "Stage 3 Test User",
    [string]$ComposeProject = ""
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
    if ($null -eq $line) {
        throw "Expected key '$Key' is missing from $EnvFile."
    }
    return (($line -split "=", 2)[1]).Trim()
}

try {
    if ([string]::IsNullOrWhiteSpace($KeycloakUsername)) {
        $KeycloakUsername = Get-EnvValue -Key "KEYCLOAK_TEST_USER"
    }
    $baseUrl = "http://localhost:$(Get-EnvValue -Key 'KEYCLOAK_HTTP_PORT')"
    $realm = Get-EnvValue -Key "KEYCLOAK_TEST_REALM"
    $adminUser = Get-EnvValue -Key "KEYCLOAK_ADMIN_USER"
    $adminPassword = Get-EnvValue -Key "KEYCLOAK_ADMIN_PASSWORD"
    $issuer = "$baseUrl/realms/$realm"
    if ([string]::IsNullOrWhiteSpace($ComposeProject)) {
        $ComposeProject = Get-EnvValue -Key "COMPOSE_PROJECT_NAME"
    }
    if ([string]::IsNullOrWhiteSpace($Email)) {
        $Email = "$KeycloakUsername-stage3@example.invalid"
    }

    $adminBody = @{
        grant_type = "password"
        client_id = "admin-cli"
        username = $adminUser
        password = $adminPassword
    }
    $adminToken = Invoke-RestMethod -Method Post `
        -Uri "$baseUrl/realms/master/protocol/openid-connect/token" `
        -Body $adminBody -ContentType "application/x-www-form-urlencoded" -TimeoutSec 15
    if ([string]::IsNullOrWhiteSpace($adminToken.access_token)) {
        throw "Keycloak admin token was not issued."
    }
    $headers = @{ Authorization = "Bearer $($adminToken.access_token)" }
    $users = @(Invoke-RestMethod -Method Get -Headers $headers `
        -Uri "$baseUrl/admin/realms/$realm/users?username=$KeycloakUsername" -TimeoutSec 15)
    if ($users.Count -ne 1) {
        throw "Keycloak user lookup returned $($users.Count) records; expected exactly one."
    }
    $subject = $users[0].id
    if ([string]::IsNullOrWhiteSpace($subject)) {
        throw "Keycloak user has no subject ID."
    }

    $sql = @"
INSERT INTO users (id, email, display_name, is_active, oidc_issuer, oidc_subject)
VALUES (gen_random_uuid(), :'email', :'display_name', true, :'issuer', :'subject')
ON CONFLICT (oidc_issuer, oidc_subject)
DO UPDATE SET is_active = true
RETURNING id;
"@
    $arguments = @(
        "compose", "--env-file", $EnvFile, "-p", $ComposeProject,
        "exec", "-T", "postgres",
        "psql", "-U", (Get-EnvValue -Key "POSTGRES_USER"),
        "-d", (Get-EnvValue -Key "POSTGRES_DB"),
        "-v", "ON_ERROR_STOP=1", "-qAt",
        "-v", "email=$Email",
        "-v", "display_name=$DisplayName",
        "-v", "issuer=$issuer",
        "-v", "subject=$subject",
        "-f", "-"
    )
    $localUserId = $sql | & docker @arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Local identity provisioning failed."
    }
    Write-Host "PASS local identity provisioned for ($issuer, $subject)" -ForegroundColor Green
    Write-Host "local_user_id=$($localUserId.Trim())"
}
finally {
    Pop-Location
}
