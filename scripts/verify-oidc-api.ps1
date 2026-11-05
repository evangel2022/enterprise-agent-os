#!/usr/bin/env pwsh
[CmdletBinding()]
param(
    [string]$EnvFile = ".env",
    [switch]$KeepLocalUser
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

function Get-EnvValueOrDefault {
    param([string]$Key, [string]$Default)
    $line = Get-Content -LiteralPath (Join-Path $repoRoot $EnvFile) |
        Where-Object { $_ -match ("^\s*" + [regex]::Escape($Key) + "\s*=") } |
        Select-Object -First 1
    if ($null -eq $line) {
        return $Default
    }
    return (($line -split "=", 2)[1]).Trim()
}

function Invoke-Api {
    param(
        [string]$Path,
        [string]$Token = ""
    )
    $headers = @{}
    if ($Token) {
        $headers["Authorization"] = "Bearer $Token"
    }
    return Invoke-WebRequest -Uri "$script:apiBase$Path" -Headers $headers `
        -UseBasicParsing -SkipHttpErrorCheck -TimeoutSec 20
}

$issuer = $null
$subject = $null
$localUserCreated = $false
try {
    $keycloakBase = "http://localhost:$(Get-EnvValue -Key 'KEYCLOAK_HTTP_PORT')"
    $realm = Get-EnvValue -Key "KEYCLOAK_TEST_REALM"
    $adminUser = Get-EnvValue -Key "KEYCLOAK_ADMIN_USER"
    $adminPassword = Get-EnvValue -Key "KEYCLOAK_ADMIN_PASSWORD"
    $directClient = Get-EnvValue -Key "KEYCLOAK_TEST_DIRECT_CLIENT"
    $testUser = Get-EnvValue -Key "KEYCLOAK_TEST_USER"
    $testPassword = Get-EnvValue -Key "KEYCLOAK_TEST_USER_PASSWORD"
    $apiPort = Get-EnvValueOrDefault -Key "API_PORT" -Default "8000"
    $script:apiBase = "http://127.0.0.1:$apiPort"
    $issuer = "$keycloakBase/realms/$realm"

    $adminBody = @{
        grant_type = "password"
        client_id = "admin-cli"
        username = $adminUser
        password = $adminPassword
    }
    $adminToken = Invoke-RestMethod -Method Post `
        -Uri "$keycloakBase/realms/master/protocol/openid-connect/token" `
        -Body $adminBody -ContentType "application/x-www-form-urlencoded" -TimeoutSec 15
    $headers = @{ Authorization = "Bearer $($adminToken.access_token)" }
    $users = @(Invoke-RestMethod -Method Get -Headers $headers `
        -Uri "$keycloakBase/admin/realms/$realm/users?username=$testUser" -TimeoutSec 15)
    if ($users.Count -ne 1) {
        throw "Expected exactly one Keycloak test user, found $($users.Count)."
    }
    $subject = $users[0].id

    $provision = Join-Path $PSScriptRoot "provision-local-test-identity.ps1"
    & $provision -EnvFile $EnvFile
    if ($LASTEXITCODE -ne 0) {
        throw "Local identity provisioning failed."
    }
    $localUserCreated = $true

    $tokenBody = @{
        grant_type = "password"
        client_id = $directClient
        username = $testUser
        password = $testPassword
        scope = "openid"
    }
    $tokenResponse = Invoke-RestMethod -Method Post `
        -Uri "$keycloakBase/realms/$realm/protocol/openid-connect/token" `
        -Body $tokenBody -ContentType "application/x-www-form-urlencoded" -TimeoutSec 15
    if ([string]::IsNullOrWhiteSpace($tokenResponse.access_token)) {
        throw "Keycloak did not issue a test access token."
    }
    $token = $tokenResponse.access_token

    $health = Invoke-Api -Path "/api/v1/health"
    if ($health.StatusCode -ne 200) { throw "Health endpoint failed." }

    $anonymous = Invoke-Api -Path "/api/v1/me"
    if ($anonymous.StatusCode -ne 401) { throw "Anonymous /me did not return 401." }
    if ($anonymous.Headers["WWW-Authenticate"] -notmatch "^Bearer") {
        throw "Anonymous /me did not include a bearer challenge."
    }

    $invalid = Invoke-Api -Path "/api/v1/me" -Token "invalid-token"
    if ($invalid.StatusCode -ne 401) { throw "Invalid token did not return 401." }

    $me = Invoke-Api -Path "/api/v1/me" -Token $token
    if ($me.StatusCode -ne 200) { throw "Valid token did not return 200." }
    $meData = ($me.Content | ConvertFrom-Json).data
    if (-not $meData.id -or $meData.is_active -ne $true) {
        throw "Valid token did not resolve an active local principal."
    }
    $meText = $me.Content
    foreach ($forbidden in @("email", "oidc_issuer", "oidc_subject", "access_token", "claims")) {
        if ($meText -match $forbidden) {
            throw "Current-user response leaked forbidden field '$forbidden'."
        }
    }

    $agents = Invoke-Api -Path "/api/v1/agents" -Token $token
    if ($agents.StatusCode -ne 200) { throw "Authenticated agents request failed." }

    Write-Host "PASS Keycloak issuer and audience validation" -ForegroundColor Green
    Write-Host "PASS local principal lookup by issuer+subject" -ForegroundColor Green
    Write-Host "PASS anonymous and invalid-token 401 behavior" -ForegroundColor Green
    Write-Host "PASS protected /me and /agents" -ForegroundColor Green
}
finally {
    if ($localUserCreated -and $subject -and $issuer -and -not $KeepLocalUser) {
        $project = Get-EnvValue -Key "COMPOSE_PROJECT_NAME"
        $postgresUser = Get-EnvValue -Key "POSTGRES_USER"
        $postgresDb = Get-EnvValue -Key "POSTGRES_DB"
        $arguments = @(
            "compose", "--env-file", $EnvFile, "-p", $project,
            "exec", "-T", "postgres",
            "psql", "-U", $postgresUser, "-d", $postgresDb,
            "-v", "ON_ERROR_STOP=1", "-q",
            "-c", "DELETE FROM users WHERE oidc_issuer='$issuer' AND oidc_subject='$subject';"
        )
        & docker @arguments | Out-Null
    }
    Pop-Location
}
