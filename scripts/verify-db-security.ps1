#!/usr/bin/env pwsh
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot

function Get-EnvValue {
    param([string]$Key)
    $line = Get-Content -LiteralPath (Join-Path $repoRoot ".env") |
        Where-Object { $_ -match ("^\s*" + [regex]::Escape($Key) + "\s*=") } |
        Select-Object -First 1
    if ($null -eq $line) {
        throw "Expected key '$Key' is missing from .env."
    }
    return (($line -split "=", 2)[1]).Trim()
}

function Invoke-AdminSql {
    param([string]$Sql)
    $Sql | docker compose exec -T postgres psql -U eaos -d enterprise_agent_os `
        -v ON_ERROR_STOP=1 -qAt -f - | Out-Null
    return $LASTEXITCODE
}

function Invoke-AppSql {
    param([string]$Sql)
    $output = $Sql | docker compose exec -T -e "PGPASSWORD=$script:appPassword" postgres `
        psql -h 127.0.0.1 -U eaos_app -d enterprise_agent_os -v ON_ERROR_STOP=1 -qAt -f - 2>&1
    return [pscustomobject]@{
        ExitCode = $LASTEXITCODE
        Output = ($output -join "`n")
    }
}

function Assert-ExpectedSuccess {
    param([string]$Name, [string]$Sql, [string]$MustContain = "")
    $result = Invoke-AppSql -Sql $Sql
    if ($result.ExitCode -ne 0) {
        throw "FAIL '$Name' unexpectedly failed: $($result.Output)"
    }
    if ($MustContain -and $result.Output -notmatch [regex]::Escape($MustContain)) {
        throw "FAIL '$Name' succeeded but did not contain expected value '$MustContain'."
    }
    Write-Host "PASS allowed: $Name" -ForegroundColor Green
}

function Assert-ExpectedDenied {
    param([string]$Name, [string]$Sql)
    $result = Invoke-AppSql -Sql $Sql
    if ($result.ExitCode -eq 0) {
        throw "FAIL '$Name' unexpectedly succeeded for eaos_app."
    }
    if ($result.Output -notmatch "permission denied|must be owner|insufficient privilege") {
        throw "FAIL '$Name' failed for an unexpected reason: $($result.Output)"
    }
    Write-Host "PASS denied: $Name" -ForegroundColor Yellow
}

$testUserId = [guid]::NewGuid().ToString()
$testIssuer = "https://stage2-test.invalid/issuer"
$testSubject = "stage2-subject-$testUserId"
$script:appPassword = Get-EnvValue -Key "APP_DB_PASSWORD"

try {
    Write-Host "Stage 2 real PostgreSQL privilege verification" -ForegroundColor Cyan

    # Role/ownership/table-level checks are evaluated by the bootstrap role.
    $roleSql = @"
SELECT rolname || '|' || rolsuper || '|' || rolbypassrls || '|' || rolcanlogin || '|' || rolcreatedb || '|' || rolcreaterole || '|' || rolinherit
FROM pg_roles WHERE rolname = 'eaos_app';
SELECT pg_has_role('eaos_app', 'eaos', 'MEMBER')::text;
SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = current_database();
SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = 'public';
SELECT pg_get_userbyid(relowner) FROM pg_class WHERE oid = 'public.users'::regclass;
SELECT has_table_privilege('eaos_app', 'public.users', 'SELECT')::text;
SELECT has_column_privilege('eaos_app', 'public.users', 'id', 'SELECT')::text;
SELECT has_column_privilege('eaos_app', 'public.users', 'oidc_issuer', 'SELECT')::text;
SELECT has_column_privilege('eaos_app', 'public.users', 'oidc_subject', 'SELECT')::text;
SELECT has_column_privilege('eaos_app', 'public.users', 'is_active', 'SELECT')::text;
SELECT has_column_privilege('eaos_app', 'public.users', 'email', 'SELECT')::text;
SELECT has_column_privilege('eaos_app', 'public.users', 'display_name', 'SELECT')::text;
SELECT has_table_privilege('eaos_app', 'public.users', 'INSERT')::text;
SELECT has_table_privilege('eaos_app', 'public.users', 'UPDATE')::text;
SELECT has_table_privilege('eaos_app', 'public.users', 'DELETE')::text;
SELECT has_table_privilege('eaos_app', 'public.users', 'TRUNCATE')::text;
"@
    $roleOutput = $roleSql | docker compose exec -T postgres psql -U eaos -d enterprise_agent_os `
        -v ON_ERROR_STOP=1 -qAt -f -
    if ($LASTEXITCODE -ne 0) {
        throw "Could not inspect PostgreSQL role/privilege metadata."
    }
    $roleLines = @($roleOutput | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    if ($roleLines[0] -ne "eaos_app|false|false|true|false|false|false") {
        throw "FAIL eaos_app role attributes: $($roleLines[0])"
    }
    if ($roleLines[1] -ne "false") {
        throw "FAIL eaos_app has a membership path to eaos."
    }
    if ($roleLines[2] -ne "eaos") {
        throw "FAIL database owner is not eaos: $($roleLines[2])"
    }
    if ($roleLines[3] -ne "pg_database_owner") {
        throw "FAIL public schema owner changed unexpectedly: $($roleLines[3])"
    }
    if ($roleLines[4] -ne "eaos") {
        throw "FAIL users table owner changed unexpectedly: $($roleLines[4])"
    }
    if ($roleLines[5] -ne "false") {
        throw "FAIL eaos_app has table-level SELECT on users."
    }
    foreach ($index in 6..9) {
        if ($roleLines[$index] -ne "true") {
            throw "FAIL expected allowed column at metadata index $index did not return true."
        }
    }
    foreach ($index in 10..15) {
        if ($roleLines[$index] -ne "false") {
            throw "FAIL unexpected restricted table/column privilege at metadata index $index."
        }
    }
    Write-Host "PASS role attributes, ownership and column metadata" -ForegroundColor Green

    # Temporary fixture: no existing users data is changed; it is removed in finally.
    $fixtureSql = @"
DELETE FROM users WHERE id = '$testUserId';
INSERT INTO users (id, email, display_name, is_active, oidc_issuer, oidc_subject)
VALUES ('$testUserId', 'stage2-test-$( $testUserId.Substring(0,8) )@example.invalid',
        'Stage 2 Fixture', true, '$testIssuer', '$testSubject');
"@
    if ((Invoke-AdminSql -Sql $fixtureSql) -ne 0) {
        throw "Could not create the temporary identity fixture."
    }

    Assert-ExpectedSuccess -Name "identity lookup by issuer and subject" `
        -Sql "SELECT id, oidc_issuer, oidc_subject, is_active FROM users WHERE oidc_issuer = '$testIssuer' AND oidc_subject = '$testSubject';" `
        -MustContain $testUserId

    Assert-ExpectedDenied -Name "restricted email column" -Sql "SELECT email FROM users LIMIT 1;"
    Assert-ExpectedDenied -Name "restricted display_name column" -Sql "SELECT display_name FROM users LIMIT 1;"
    Assert-ExpectedDenied -Name "SELECT * from users" -Sql "SELECT * FROM users LIMIT 1;"
    Assert-ExpectedDenied -Name "INSERT into users" -Sql "INSERT INTO users (id,email,display_name,is_active) VALUES ('$( [guid]::NewGuid() )','insert-forbidden@example.invalid','Forbidden',true);"
    Assert-ExpectedDenied -Name "UPDATE users" -Sql "UPDATE users SET display_name = 'Forbidden' WHERE id = '$testUserId';"
    Assert-ExpectedDenied -Name "DELETE from users" -Sql "DELETE FROM users WHERE id = '$testUserId';"
    Assert-ExpectedDenied -Name "TRUNCATE users" -Sql "TRUNCATE TABLE users;"
    Assert-ExpectedDenied -Name "SET ROLE eaos" -Sql "SET ROLE eaos;"
    Assert-ExpectedDenied -Name "CREATE TABLE in public" -Sql "CREATE TABLE public.eaos_app_should_not_create (id integer);"
    Assert-ExpectedDenied -Name "ALTER users" -Sql "ALTER TABLE users ADD COLUMN forbidden text;"
    Assert-ExpectedDenied -Name "DROP users" -Sql "DROP TABLE users;"
    Assert-ExpectedDenied -Name "read tenants without grant" -Sql "SELECT id FROM tenants LIMIT 1;"
    Assert-ExpectedDenied -Name "read tenant_memberships without grant" -Sql "SELECT id FROM tenant_memberships LIMIT 1;"
    Assert-ExpectedDenied -Name "INSERT tenants" -Sql "INSERT INTO tenants (id,slug,name,status) VALUES ('$( [guid]::NewGuid() )','forbidden-tenant','Forbidden','active');"
    Assert-ExpectedDenied -Name "UPDATE tenants" -Sql "UPDATE tenants SET name = 'Forbidden' WHERE false;"
    Assert-ExpectedDenied -Name "DELETE tenants" -Sql "DELETE FROM tenants WHERE false;"
    Assert-ExpectedDenied -Name "TRUNCATE tenants" -Sql "TRUNCATE TABLE tenants;"
    Assert-ExpectedDenied -Name "INSERT tenant_memberships" -Sql "INSERT INTO tenant_memberships (id,tenant_id,user_id,role) VALUES ('$( [guid]::NewGuid() )','$( [guid]::NewGuid() )','$testUserId','viewer');"
    Assert-ExpectedDenied -Name "UPDATE tenant_memberships" -Sql "UPDATE tenant_memberships SET role = 'owner' WHERE false;"
    Assert-ExpectedDenied -Name "DELETE tenant_memberships" -Sql "DELETE FROM tenant_memberships WHERE false;"
    Assert-ExpectedDenied -Name "TRUNCATE tenant_memberships" -Sql "TRUNCATE TABLE tenant_memberships;"
    Assert-ExpectedDenied -Name "read alembic_version" -Sql "SELECT version_num FROM alembic_version LIMIT 1;"
    Assert-ExpectedSuccess -Name "app connection" -Sql "SELECT 1;" -MustContain "1"

    Write-Host "All real PostgreSQL security assertions passed." -ForegroundColor Green
}
finally {
    $cleanupSql = "DELETE FROM users WHERE id = '$testUserId';"
    Invoke-AdminSql -Sql $cleanupSql | Out-Null
    Pop-Location
}
