#!/usr/bin/env pwsh
[CmdletBinding()]
param(
    [switch]$SkipContainer
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot
. (Join-Path $PSScriptRoot "lib\api-environment.ps1")

function Get-EnvValue {
    param([string]$Key)
    $line = Get-Content -LiteralPath (Join-Path $repoRoot ".env") |
        Where-Object { $_ -match ("^\s*" + [regex]::Escape($Key) + "\s*=") } |
        Select-Object -First 1
    if ($null -eq $line) { throw "Missing .env key: $Key" }
    return (($line -split "=", 2)[1]).Trim()
}

$evidence = "openspec\changes\phase-1-b-identity-tenancy-registry\evidence\stage-6"
New-Item -ItemType Directory -Force -Path $evidence | Out-Null
$log = "$evidence\stage6-0-api.log"
$apiLog = "$evidence\stage6-0-host-api.log"
$stamp = (Get-Date).ToString("yyyyMMddHHmmss")
$db = "eaos_stage60_$stamp"
$hostPort = 8014
$containerPort = 8013
$containerName = "eaos-stage60-api-$stamp"
$created = $false
$apiProcess = $null
$containerStarted = $false
$apiImage = "eaos-api:stage60"

$adminPassword = Get-EnvValue -Key "POSTGRES_PASSWORD"
$appPassword = Get-EnvValue -Key "APP_DB_PASSWORD"
$keycloakPort = Get-EnvValue -Key "KEYCLOAK_HTTP_PORT"
$keycloakRealm = Get-EnvValue -Key "KEYCLOAK_TEST_REALM"
$directClient = Get-EnvValue -Key "KEYCLOAK_TEST_DIRECT_CLIENT"
$testPassword = Get-EnvValue -Key "KEYCLOAK_TEST_USER_PASSWORD"
$keycloakAdminUser = Get-EnvValue -Key "KEYCLOAK_ADMIN_USER"
$keycloakAdminPassword = Get-EnvValue -Key "KEYCLOAK_ADMIN_PASSWORD"
$issuer = Get-EnvValue -Key "OIDC_ISSUER_URL"

try {
    docker compose --profile keycloak -f docker-compose.yml -f docker-compose.test.yml up -d --wait postgres redis opa keycloak-db keycloak 2>&1 |
        Tee-Object -FilePath $log -Append
    if ($LASTEXITCODE -ne 0) { throw "Could not start test dependencies." }

    docker compose exec -T postgres createdb -U eaos -T template0 $db 2>&1 |
        Tee-Object -FilePath $log -Append
    if ($LASTEXITCODE -ne 0) { throw "Could not create Stage 6.0 database." }
    $created = $true

    $oldDb = $env:POSTGRES_DB
    $env:POSTGRES_DB = $db
    $env:POSTGRES_HOST = "127.0.0.1"
    $env:POSTGRES_USER = "eaos"
    $env:POSTGRES_PASSWORD = $adminPassword
    try {
        uv run --directory backend alembic upgrade head 2>&1 |
            Tee-Object -FilePath $log -Append
        if ($LASTEXITCODE -ne 0) { throw "Migration to 0007 failed." }
    }
    finally {
        $env:POSTGRES_DB = $oldDb
    }

    # Host-run API: only app runtime variables are exported. The API Settings
    # model has no owner password or migration URL, and the process environment
    # deliberately does not contain POSTGRES_PASSWORD.
    Remove-Item Env:POSTGRES_PASSWORD,Env:POSTGRES_USER -ErrorAction SilentlyContinue
    $apiBase = "http://127.0.0.1:$hostPort"
    $apiProcess = Start-ApiProcess -RepoRoot $repoRoot -Port $hostPort `
        -EnvFile ($script:ProtectedApiEnvFile) `
        -EnvironmentName "test" -PostgresDb $db `
        -LogPath $apiLog -ErrorLogPath "$apiLog.err"
    if ($null -eq $apiProcess) { throw "Could not start host API." }

    $ready = $false
    for ($attempt = 1; $attempt -le 90; $attempt++) {
        try {
            $health = Invoke-WebRequest -Uri "$apiBase/api/v1/health" -UseBasicParsing -TimeoutSec 3
            if ($health.StatusCode -eq 200) { $ready = $true; break }
        }
        catch {
            Start-Sleep -Milliseconds 500
        }
    }
    if (-not $ready) {
        if (Test-Path $apiLog) { Get-Content $apiLog -Tail 100 }
        if (Test-Path "$apiLog.err") { Get-Content "$apiLog.err" -Tail 100 }
        throw "Host API did not become ready without POSTGRES_PASSWORD."
    }
    Write-Output "HOST_API_READY=$apiBase" | Tee-Object -FilePath $log -Append

    $env:STAGE60_DB = $db
    $env:STAGE60_ADMIN_PASSWORD = $adminPassword
    $env:STAGE60_APP_PASSWORD = $appPassword
    $env:STAGE60_API_BASE = $apiBase
    $env:STAGE60_KEYCLOAK_BASE = "http://localhost:$keycloakPort"
    $env:STAGE60_KEYCLOAK_REALM = $keycloakRealm
    $env:STAGE60_DIRECT_CLIENT = $directClient
    $env:STAGE60_TEST_PASSWORD = $testPassword
    $env:STAGE60_KEYCLOAK_ADMIN_USER = $keycloakAdminUser
    $env:STAGE60_KEYCLOAK_ADMIN_PASSWORD = $keycloakAdminPassword
    $env:STAGE60_ISSUER = $issuer
    $oldPythonPath = $env:PYTHONPATH
    $env:PYTHONPATH = (Join-Path $repoRoot "backend")
    try {
        $scriptPath = (Resolve-Path (Join-Path $repoRoot "scripts/verify-stage6-0.py")).Path
        uv run --directory backend python $scriptPath 2>&1 |
            Tee-Object -FilePath $log -Append
        if ($LASTEXITCODE -ne 0) { throw "Stage 6.0 tenant discovery tests failed." }
    }
    finally {
        $env:PYTHONPATH = $oldPythonPath
    }

    if (-not $SkipContainer) {
        Write-Output "=== BUILD API IMAGE ===" | Tee-Object -FilePath $log -Append
        docker build -f apps/api/Dockerfile -t $apiImage . 2>&1 |
            Tee-Object -FilePath $log -Append
        if ($LASTEXITCODE -ne 0) { throw "API image build failed." }

        docker run --rm --entrypoint /bin/sh $apiImage -c "test ! -e /app/.env" 2>&1 |
            Tee-Object -FilePath $log -Append
        if ($LASTEXITCODE -ne 0) { throw "API image unexpectedly contains /app/.env." }

        docker run -d --rm --name $containerName `
            --network enterprise-agent-os_default `
            -p "127.0.0.1:${containerPort}:8000" `
            -e ENVIRONMENT=test `
            -e POSTGRES_HOST=postgres `
            -e POSTGRES_PORT=5432 `
            -e POSTGRES_DB=$db `
            -e APP_DB_USER=eaos_app `
            -e APP_DB_PASSWORD=$appPassword `
            -e REDIS_URL=redis://redis:6379/0 `
            -e OPA_URL=http://opa:8181 `
            $apiImage 2>&1 | Tee-Object -FilePath $log -Append
        if ($LASTEXITCODE -ne 0) { throw "Container API failed to start." }
        $containerStarted = $true

        $containerReady = $false
        for ($attempt = 1; $attempt -le 90; $attempt++) {
            try {
                $health = Invoke-WebRequest -Uri "http://127.0.0.1:$containerPort/api/v1/health" -UseBasicParsing -TimeoutSec 3
                if ($health.StatusCode -eq 200) { $containerReady = $true; break }
            }
            catch {
                Start-Sleep -Milliseconds 500
            }
        }
        if (-not $containerReady) {
            docker logs $containerName 2>&1 | Tee-Object -FilePath $log -Append
            throw "Container API did not become ready."
        }
        $containerEnv = docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' $containerName 2>&1
        $ownerCredentialPresent = @($containerEnv | Where-Object { $_ -match '^POSTGRES_PASSWORD=' }).Count -gt 0
        if ($ownerCredentialPresent) { throw "Container API received POSTGRES_PASSWORD." }
        Write-Output "CONTAINER_API_READY=http://127.0.0.1:$containerPort" | Tee-Object -FilePath $log -Append

        Write-Output "=== COMPOSE MIGRATION SERVICE ===" | Tee-Object -FilePath $log -Append
        $env:POSTGRES_DB = $db
        docker compose --profile migration run --rm migrate 2>&1 |
            Tee-Object -FilePath $log -Append
        if ($LASTEXITCODE -ne 0) { throw "Compose migration service failed." }
        $head = docker compose exec -T postgres psql -U eaos -d $db -qAt -c "SELECT version_num FROM alembic_version;" 2>&1
        Write-Output "MIGRATION_HEAD=$head" | Tee-Object -FilePath $log -Append
        if ($head.Trim() -ne "0007_agent_rls_grants") { throw "Unexpected migration head." }
    }
}
finally {
    Remove-Item Env:STAGE60_DB,Env:STAGE60_ADMIN_PASSWORD,Env:STAGE60_APP_PASSWORD,
        Env:STAGE60_API_BASE,Env:STAGE60_KEYCLOAK_BASE,Env:STAGE60_KEYCLOAK_REALM,
        Env:STAGE60_DIRECT_CLIENT,Env:STAGE60_TEST_PASSWORD,Env:STAGE60_KEYCLOAK_ADMIN_USER,
        Env:STAGE60_KEYCLOAK_ADMIN_PASSWORD,Env:STAGE60_ISSUER -ErrorAction SilentlyContinue
    if ($containerStarted) {
        docker stop $containerName 2>&1 | Out-Null
    }
    if ($null -ne $apiProcess) {
        & taskkill /PID $apiProcess.Id /T /F 2>&1 | Out-Null
    }
    if ($created) {
        docker compose exec -T postgres dropdb -U eaos --if-exists --force $db 2>&1 |
            Tee-Object -FilePath $log -Append
    }
    Pop-Location
}
