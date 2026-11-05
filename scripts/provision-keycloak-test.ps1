#!/usr/bin/env pwsh
[CmdletBinding()]
param(
    [string]$EnvFile = ".env"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$script:envFile = $EnvFile
Push-Location $repoRoot

function Get-EnvValue {
    param([string]$Key)
    $line = Get-Content -LiteralPath (Join-Path $repoRoot $script:envFile) |
        Where-Object { $_ -match ("^\s*" + [regex]::Escape($Key) + "\s*=") } |
        Select-Object -First 1
    if ($null -eq $line) {
        throw "Expected key '$Key' is missing from $script:envFile."
    }
    return (($line -split "=", 2)[1]).Trim()
}

function Wait-ForTestRealm {
    param([string]$BaseUrl, [string]$Realm)
    for ($attempt = 1; $attempt -le 60; $attempt++) {
        try {
            $response = Invoke-WebRequest -Uri "$BaseUrl/realms/$Realm/.well-known/openid-configuration" `
                -UseBasicParsing -TimeoutSec 5
            if ($response.StatusCode -eq 200) {
                return ($response.Content | ConvertFrom-Json)
            }
        }
        catch {
            Start-Sleep -Seconds 2
        }
    }
    throw "Test realm '$Realm' did not become discoverable."
}

function ConvertFrom-Base64Url {
    param([string]$Value)
    $normalized = $Value.Replace("-", "+").Replace("_", "/")
    switch ($normalized.Length % 4) {
        2 { $normalized += "==" }
        3 { $normalized += "=" }
        1 { throw "Malformed base64url JWT segment." }
    }
    return [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($normalized))
}

$baseUrl = "http://localhost:$(Get-EnvValue -Key 'KEYCLOAK_HTTP_PORT')"
$realm = Get-EnvValue -Key "KEYCLOAK_TEST_REALM"
$directClientId = Get-EnvValue -Key "KEYCLOAK_TEST_DIRECT_CLIENT"
$consoleClientId = "enterprise-agent-os-console-test"
$adminUsername = Get-EnvValue -Key "KEYCLOAK_ADMIN_USER"
$adminPassword = Get-EnvValue -Key "KEYCLOAK_ADMIN_PASSWORD"
$testUsername = Get-EnvValue -Key "KEYCLOAK_TEST_USER"
$testPassword = Get-EnvValue -Key "KEYCLOAK_TEST_USER_PASSWORD"
$apiAudience = "enterprise-agent-os-api"

try {
    Write-Host "Waiting for Keycloak test realm at $baseUrl..." -ForegroundColor Cyan
    $null = Wait-ForTestRealm -BaseUrl $baseUrl -Realm $realm
    $discovery = Invoke-RestMethod -Method Get `
        -Uri "$baseUrl/realms/$realm/.well-known/openid-configuration" -TimeoutSec 15
    if ($discovery.issuer -ne "$baseUrl/realms/$realm") {
        throw "Unexpected test realm issuer: $($discovery.issuer)"
    }

    $adminBody = @{
        grant_type = "password"
        client_id = "admin-cli"
        username = $adminUsername
        password = $adminPassword
    }
    $adminToken = Invoke-RestMethod -Method Post `
        -Uri "$baseUrl/realms/master/protocol/openid-connect/token" `
        -Body $adminBody -ContentType "application/x-www-form-urlencoded" -TimeoutSec 15
    if ([string]::IsNullOrWhiteSpace($adminToken.access_token)) {
        throw "Keycloak admin token was not issued."
    }
    $headers = @{ Authorization = "Bearer $($adminToken.access_token)" }

    $directClients = @(Invoke-RestMethod -Method Get -Headers $headers `
        -Uri "$baseUrl/admin/realms/$realm/clients?clientId=$directClientId" -TimeoutSec 15)
    $consoleClients = @(Invoke-RestMethod -Method Get -Headers $headers `
        -Uri "$baseUrl/admin/realms/$realm/clients?clientId=$consoleClientId" -TimeoutSec 15)
    if ($directClients.Count -ne 1) { throw "Test direct client was not found exactly once." }
    if ($consoleClients.Count -ne 1) { throw "Test SPA client was not found exactly once." }
    if ($directClients[0].directAccessGrantsEnabled -ne $true) {
        throw "Test direct client does not enable Direct Access Grant."
    }
    if ($directClients[0].standardFlowEnabled -ne $false) {
        throw "Test direct client unexpectedly enables browser standard flow."
    }
    if ($consoleClients[0].directAccessGrantsEnabled -ne $false) {
        throw "Test SPA client enables Direct Access Grant."
    }
    if ($consoleClients[0].standardFlowEnabled -ne $true) {
        throw "Test SPA client does not enable standard Authorization Code flow."
    }

    $userRepresentation = @{
        username = $testUsername
        enabled = $true
        email = "$testUsername@example.invalid"
        firstName = "Stage"
        lastName = "Two Test"
        emailVerified = $true
    }
    $usersResponse = Invoke-WebRequest -Method Get -Headers $headers `
        -Uri "$baseUrl/admin/realms/$realm/users?username=$testUsername" -TimeoutSec 15
    $users = @()
    if ($usersResponse.Content.Trim() -ne "[]" -and -not [string]::IsNullOrWhiteSpace($usersResponse.Content)) {
        $users = @($usersResponse.Content | ConvertFrom-Json)
    }

    $userId = $null
    if ($users.Count -eq 1) {
        $userId = $users[0].id
    }
    if ($users.Count -gt 1) {
        throw "Test user lookup returned more than one record."
    }
    if (-not $userId) {
        $createResponse = Invoke-WebRequest -Method Post -Headers $headers `
            -Uri "$baseUrl/admin/realms/$realm/users" `
            -Body ($userRepresentation | ConvertTo-Json -Compress) -ContentType "application/json" `
            -TimeoutSec 15 -SkipHttpErrorCheck
        if ($createResponse.StatusCode -notin @(201, 204)) {
            throw "Keycloak user creation failed with HTTP $($createResponse.StatusCode): $($createResponse.Content)"
        }
        $location = $createResponse.Headers['Location']
        if ($location) {
            $userId = ($location -split '/')[-1]
        }
        for ($attempt = 1; $attempt -le 10 -and -not $userId; $attempt++) {
            Start-Sleep -Milliseconds 700
            $lookup = Invoke-WebRequest -Method Get -Headers $headers `
                -Uri "$baseUrl/admin/realms/$realm/users?username=$testUsername" -TimeoutSec 15
            if ($lookup.Content.Trim() -ne "[]" -and -not [string]::IsNullOrWhiteSpace($lookup.Content)) {
                $found = @($lookup.Content | ConvertFrom-Json)
                if ($found.Count -eq 1) {
                    $userId = $found[0].id
                }
            }
        }
    }
    if (-not $userId) { throw "Test user was not created or found." }
    $credential = @{ type = "password"; value = $testPassword; temporary = $false }
    Invoke-RestMethod -Method Put -Headers $headers `
        -Uri "$baseUrl/admin/realms/$realm/users/$userId/reset-password" `
        -Body ($credential | ConvertTo-Json -Compress) -ContentType "application/json" -TimeoutSec 15

    $directBody = @{
        grant_type = "password"
        client_id = $directClientId
        username = $testUsername
        password = $testPassword
        scope = "openid"
    }
    $tokenResponse = Invoke-RestMethod -Method Post -Uri "$($discovery.token_endpoint)" `
        -Body $directBody -ContentType "application/x-www-form-urlencoded" -TimeoutSec 15
    if ([string]::IsNullOrWhiteSpace($tokenResponse.access_token)) {
        throw "Test direct client did not return a genuine access token."
    }
    $segments = $tokenResponse.access_token.Split(".")
    if ($segments.Count -ne 3) { throw "Direct access token is not a JWS." }
    $claims = ConvertFrom-Base64Url -Value $segments[1] | ConvertFrom-Json
    if ($claims.iss -ne $discovery.issuer) { throw "Token issuer does not match the test realm." }
    $audiences = @($claims.aud)
    if ($audiences -notcontains $apiAudience) { throw "Token is missing the API audience." }
    if ([string]::IsNullOrWhiteSpace($claims.sub)) { throw "Token is missing subject." }

    $spaBody = @{
        grant_type = "password"
        client_id = $consoleClientId
        username = $testUsername
        password = $testPassword
        scope = "openid"
    }
    $spaResponse = Invoke-WebRequest -Method Post -Uri "$($discovery.token_endpoint)" `
        -Body $spaBody -ContentType "application/x-www-form-urlencoded" -TimeoutSec 15 -SkipHttpErrorCheck
    if ($spaResponse.StatusCode -lt 400) {
        throw "Test SPA client unexpectedly issued a Direct Access Grant token."
    }

    Write-Host "PASS Keycloak test realm discovery and issuer" -ForegroundColor Green
    Write-Host "PASS test direct client enables Direct Access Grant only" -ForegroundColor Green
    Write-Host "PASS test SPA client disables Direct Access Grant and rejects password grant" -ForegroundColor Green
    Write-Host "PASS test user was provisioned in the isolated realm" -ForegroundColor Green
    Write-Host "PASS genuine direct token issued with API audience and subject" -ForegroundColor Green
}
finally {
    Pop-Location
}
