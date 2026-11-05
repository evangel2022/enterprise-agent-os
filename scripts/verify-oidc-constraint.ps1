#!/usr/bin/env pwsh
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot

function Invoke-Sql {
    param([string]$Sql)
    $output = $Sql | docker compose exec -T postgres psql -U eaos -d enterprise_agent_os `
        -v ON_ERROR_STOP=1 -qAt -f - 2>&1
    return [pscustomobject]@{
        ExitCode = $LASTEXITCODE
        Output = ($output -join "`n")
    }
}

function Assert-Success {
    param([string]$Name, [string]$Sql, [string]$MustContain = "")
    $result = Invoke-Sql -Sql $Sql
    if ($result.ExitCode -ne 0) {
        throw "FAIL '$Name' unexpectedly failed: $($result.Output)"
    }
    if ($MustContain -and $result.Output -notmatch [regex]::Escape($MustContain)) {
        throw "FAIL '$Name' did not contain expected output '$MustContain'."
    }
    Write-Host "PASS allowed: $Name" -ForegroundColor Green
}

function Assert-Denied {
    param([string]$Name, [string]$Sql, [string]$ExpectedText)
    $result = Invoke-Sql -Sql $Sql
    if ($result.ExitCode -eq 0) {
        throw "FAIL '$Name' unexpectedly succeeded."
    }
    if ($result.Output -notmatch [regex]::Escape($ExpectedText)) {
        throw "FAIL '$Name' failed for an unexpected reason: $($result.Output)"
    }
    Write-Host "PASS denied: $Name" -ForegroundColor Yellow
}

function New-UserValues {
    param([string]$Suffix, [string]$Issuer, [string]$Subject)
    $id = [guid]::NewGuid().ToString()
    $email = "oidc-constraint-$Suffix-$id@example.invalid"
    return @{
        Id = $id
        Email = $email
        Issuer = $Issuer
        Subject = $Subject
    }
}

try {
    Write-Host "Stage 2 Closure: OIDC issuer/subject pair constraint verification" -ForegroundColor Cyan

    $metadata = Invoke-Sql -Sql @"
SELECT conname || '|' || pg_get_constraintdef(oid)
FROM pg_constraint WHERE conrelid='public.users'::regclass AND conname='ck_users_oidc_identity_pair';
SELECT version_num FROM alembic_version;
"@
    if ($metadata.ExitCode -ne 0) {
        throw "Could not inspect OIDC constraint metadata: $($metadata.Output)"
    }
    if ($metadata.Output -notmatch "ck_users_oidc_identity_pair\|") {
        throw "Expected ck_users_oidc_identity_pair is missing."
    }
    if ($metadata.Output -notmatch "0003_oidc_pair_constraint") {
        throw "Expected Alembic head 0003_oidc_pair_constraint is missing."
    }
    Write-Host "PASS constraint and migration head present" -ForegroundColor Green

    $bothNull = New-UserValues -Suffix "null" -Issuer $null -Subject $null
    Assert-Success -Name "both identity fields null" -Sql @"
BEGIN;
INSERT INTO users (id,email,display_name,is_active,oidc_issuer,oidc_subject)
VALUES ('$($bothNull.Id)','$($bothNull.Email)','Both Null',true,NULL,NULL);
ROLLBACK;
"@

    $bothSet = New-UserValues -Suffix "pair" -Issuer "https://issuer-a.invalid" -Subject "subject-pair"
    Assert-Success -Name "both identity fields set" -Sql @"
BEGIN;
INSERT INTO users (id,email,display_name,is_active,oidc_issuer,oidc_subject)
VALUES ('$($bothSet.Id)','$($bothSet.Email)','Both Set',true,'$($bothSet.Issuer)','$($bothSet.Subject)');
ROLLBACK;
"@

    $issuerOnly = New-UserValues -Suffix "issuer-only" -Issuer "https://issuer-only.invalid" -Subject $null
    Assert-Denied -Name "issuer without subject" -ExpectedText "ck_users_oidc_identity_pair" -Sql @"
BEGIN;
INSERT INTO users (id,email,display_name,is_active,oidc_issuer,oidc_subject)
VALUES ('$($issuerOnly.Id)','$($issuerOnly.Email)','Issuer Only',true,'$($issuerOnly.Issuer)',NULL);
ROLLBACK;
"@

    $subjectOnly = New-UserValues -Suffix "subject-only" -Issuer $null -Subject "subject-only"
    Assert-Denied -Name "subject without issuer" -ExpectedText "ck_users_oidc_identity_pair" -Sql @"
BEGIN;
INSERT INTO users (id,email,display_name,is_active,oidc_issuer,oidc_subject)
VALUES ('$($subjectOnly.Id)','$($subjectOnly.Email)','Subject Only',true,NULL,'$($subjectOnly.Subject)');
ROLLBACK;
"@

    $duplicate1 = New-UserValues -Suffix "dup1" -Issuer "https://issuer-dup.invalid" -Subject "subject-dup"
    $duplicate2 = New-UserValues -Suffix "dup2" -Issuer "https://issuer-dup.invalid" -Subject "subject-dup"
    Assert-Denied -Name "duplicate issuer+subject pair" -ExpectedText "uq_users_oidc_identity" -Sql @"
BEGIN;
INSERT INTO users (id,email,display_name,is_active,oidc_issuer,oidc_subject)
VALUES ('$($duplicate1.Id)','$($duplicate1.Email)','Duplicate One',true,'$($duplicate1.Issuer)','$($duplicate1.Subject)');
INSERT INTO users (id,email,display_name,is_active,oidc_issuer,oidc_subject)
VALUES ('$($duplicate2.Id)','$($duplicate2.Email)','Duplicate Two',true,'$($duplicate2.Issuer)','$($duplicate2.Subject)');
ROLLBACK;
"@

    $sameSubjectA = New-UserValues -Suffix "same-subject-a" -Issuer "https://issuer-a.invalid" -Subject "shared-subject"
    $sameSubjectB = New-UserValues -Suffix "same-subject-b" -Issuer "https://issuer-b.invalid" -Subject "shared-subject"
    Assert-Success -Name "same subject with different issuer" -Sql @"
BEGIN;
INSERT INTO users (id,email,display_name,is_active,oidc_issuer,oidc_subject)
VALUES ('$($sameSubjectA.Id)','$($sameSubjectA.Email)','Same Subject A',true,'$($sameSubjectA.Issuer)','$($sameSubjectA.Subject)');
INSERT INTO users (id,email,display_name,is_active,oidc_issuer,oidc_subject)
VALUES ('$($sameSubjectB.Id)','$($sameSubjectB.Email)','Same Subject B',true,'$($sameSubjectB.Issuer)','$($sameSubjectB.Subject)');
ROLLBACK;
"@

    $sameIssuerA = New-UserValues -Suffix "same-issuer-a" -Issuer "https://issuer-shared.invalid" -Subject "subject-a"
    $sameIssuerB = New-UserValues -Suffix "same-issuer-b" -Issuer "https://issuer-shared.invalid" -Subject "subject-b"
    Assert-Success -Name "same issuer with different subject" -Sql @"
BEGIN;
INSERT INTO users (id,email,display_name,is_active,oidc_issuer,oidc_subject)
VALUES ('$($sameIssuerA.Id)','$($sameIssuerA.Email)','Same Issuer A',true,'$($sameIssuerA.Issuer)','$($sameIssuerA.Subject)');
INSERT INTO users (id,email,display_name,is_active,oidc_issuer,oidc_subject)
VALUES ('$($sameIssuerB.Id)','$($sameIssuerB.Email)','Same Issuer B',true,'$($sameIssuerB.Issuer)','$($sameIssuerB.Subject)');
ROLLBACK;
"@

    $count = Invoke-Sql -Sql "SELECT count(*) FROM users;"
    if ($count.ExitCode -ne 0 -or $count.Output.Trim() -ne "0") {
        throw "Temporary OIDC constraint test rows were not rolled back: $($count.Output)"
    }
    Write-Host "PASS no permanent OIDC fixture rows; users count = 0" -ForegroundColor Green
    Write-Host "All OIDC issuer/subject pair constraint assertions passed." -ForegroundColor Green
}
finally {
    Pop-Location
}
