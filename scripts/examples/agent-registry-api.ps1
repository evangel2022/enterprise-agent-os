#!/usr/bin/env pwsh
<#
.SYNOPSIS
Copyable PowerShell examples for the authenticated Agent Registry API.

.DESCRIPTION
Requires a real bearer token and a tenant with an active owner membership.
Never embeds a password, token, refresh token, client secret, or private key.

Required environment variables (or parameters):
  EAOS_API_BASE       e.g. http://127.0.0.1:8000
  EAOS_ACCESS_TOKEN   real Keycloak access token
  EAOS_TENANT_ID      tenant UUID where the user is Owner/Admin

Optional:
  EAOS_WRONG_TENANT_ID  valid UUID without membership; used for the 403 example
  EAOS_EXAMPLE_SLUG     unique slug; generated when omitted

The script creates one Agent, exercises CRUD/lifecycle/events, verifies selected
error responses, and archives the Agent at the end. It never physically deletes
data; use a dedicated test tenant and a disposable environment for repeated runs.
#>
[CmdletBinding()]
param(
    [string]$ApiBase = $env:EAOS_API_BASE,
    [string]$AccessToken = $env:EAOS_ACCESS_TOKEN,
    [string]$TenantId = $env:EAOS_TENANT_ID,
    [string]$WrongTenantId = $env:EAOS_WRONG_TENANT_ID,
    [string]$Slug = $env:EAOS_EXAMPLE_SLUG
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($ApiBase)) {
    throw "Set EAOS_API_BASE (for example http://127.0.0.1:8000)."
}
if ([string]::IsNullOrWhiteSpace($AccessToken)) {
    throw "Set EAOS_ACCESS_TOKEN to a real Keycloak access token. Never hardcode it."
}
if ([string]::IsNullOrWhiteSpace($TenantId)) {
    throw "Set EAOS_TENANT_ID to a tenant UUID with an active owner/admin membership."
}
if ([string]::IsNullOrWhiteSpace($Slug)) {
    $Slug = "stage57-example-$([guid]::NewGuid().ToString('N').Substring(0, 8))"
}

$ApiBase = $ApiBase.TrimEnd("/")
$baseHeaders = @{
    Authorization = "Bearer $AccessToken"
}
$tenantHeaders = @{
    Authorization = "Bearer $AccessToken"
    "X-Tenant-ID" = $TenantId
}

function Invoke-Api {
    param(
        [Parameter(Mandatory)][string]$Method,
        [Parameter(Mandatory)][string]$Path,
        [object]$Body,
        [hashtable]$Headers = $tenantHeaders
    )
    $parameters = @{
        Method = $Method
        Uri = "$ApiBase$Path"
        Headers = $Headers
        UseBasicParsing = $true
        SkipHttpErrorCheck = $true
        TimeoutSec = 30
    }
    if ($null -ne $Body) {
        $parameters["Body"] = ($Body | ConvertTo-Json -Depth 10 -Compress)
        $parameters["ContentType"] = "application/json"
    }
    return Invoke-WebRequest @parameters
}

function Assert-Status {
    param(
        [Parameter(Mandatory)]$Response,
        [Parameter(Mandatory)][int[]]$Expected,
        [Parameter(Mandatory)][string]$Name
    )
    if ($Response.StatusCode -notin $Expected) {
        $safeBody = if ($Response.Content) { $Response.Content.Substring(0, [Math]::Min(300, $Response.Content.Length)) } else { "" }
        throw "$Name failed: expected $($Expected -join '/'), got $($Response.StatusCode). $safeBody"
    }
    Write-Host "PASS $Name ($($Response.StatusCode))" -ForegroundColor Green
}

function Read-Json {
    param([Parameter(Mandatory)]$Response)
    return ($Response.Content | ConvertFrom-Json)
}

Write-Host "Agent Registry API examples: $ApiBase" -ForegroundColor Cyan
Write-Host "Tenant: $TenantId" -ForegroundColor Cyan

# 1. Current principal (no X-Tenant-ID required).
$me = Invoke-Api -Method GET -Path "/api/v1/me" -Headers $baseHeaders
Assert-Status -Response $me -Expected @(200) -Name "GET /me"
$principal = (Read-Json $me).data

# 2. Tenant-scoped list, page size and filters.
$list = Invoke-Api -Method GET -Path "/api/v1/agents?page_size=2&agent_type=assistant&risk_level=low" -Headers $tenantHeaders
Assert-Status -Response $list -Expected @(200) -Name "GET /agents (pagination/filter)"
$listData = (Read-Json $list).data
Write-Host "  returned=$($listData.items.Count) has_more=$($listData.has_more)" -ForegroundColor DarkGray

# 3. Create.
$createBody = @{
    slug = $Slug
    name = "Stage 5.7 Example Agent"
    description = "Created by the documented PowerShell examples."
    agent_type = "assistant"
    risk_level = "low"
    config = @{
        schema_version = 1
        tags = @("stage57", "example")
        declared_tools = @()
    }
}
$created = Invoke-Api -Method POST -Path "/api/v1/agents" -Body $createBody
Assert-Status -Response $created -Expected @(201) -Name "POST /agents"
$agent = (Read-Json $created).data
$agentId = [string]$agent.id
$currentETag = [string]$created.Headers["ETag"]
Write-Host "  agent_id=$agentId etag=$currentETag" -ForegroundColor DarkGray

# 4. Read detail.
$detail = Invoke-Api -Method GET -Path "/api/v1/agents/$agentId"
Assert-Status -Response $detail -Expected @(200) -Name "GET /agents/{id}"
$detailETag = [string]$detail.Headers["ETag"]
if ($detailETag -ne $currentETag) { throw "Detail ETag mismatch." }

# 5. Update with If-Match.
$patchHeaders = @{
    Authorization = "Bearer $AccessToken"
    "X-Tenant-ID" = $TenantId
    "If-Match" = $currentETag
}
$patched = Invoke-Api -Method PATCH -Path "/api/v1/agents/$agentId" -Headers $patchHeaders -Body @{
    name = "Stage 5.7 Example Agent (updated)"
}
Assert-Status -Response $patched -Expected @(200) -Name "PATCH /agents/{id}"
$currentETag = [string]$patched.Headers["ETag"]

# 6. Stale ETag -> 412, missing If-Match -> 428.
$staleHeaders = @{
    Authorization = "Bearer $AccessToken"
    "X-Tenant-ID" = $TenantId
    "If-Match" = '"agent-r1"'
}
$stale = Invoke-Api -Method PATCH -Path "/api/v1/agents/$agentId" -Headers $staleHeaders -Body @{
    name = "stale"
}
Assert-Status -Response $stale -Expected @(412) -Name "PATCH stale ETag -> 412"

$missingMatch = Invoke-Api -Method PATCH -Path "/api/v1/agents/$agentId" -Body @{
    name = "missing if-match"
}
Assert-Status -Response $missingMatch -Expected @(428) -Name "PATCH missing If-Match -> 428"

function Invoke-Lifecycle {
    param(
        [Parameter(Mandatory)][string]$Operation,
        [Parameter(Mandatory)][string]$ETag,
        [Parameter(Mandatory)][AllowEmptyString()][string]$Reason,
        [Parameter(Mandatory)][int]$Expected
    )
    $headers = @{
        Authorization = "Bearer $AccessToken"
        "X-Tenant-ID" = $TenantId
        "If-Match" = $ETag
    }
    $response = Invoke-Api -Method POST -Path "/api/v1/agents/$agentId/$Operation" -Headers $headers -Body @{
        reason = $Reason
    }
    Assert-Status -Response $response -Expected @($Expected) -Name "POST /agents/{id}/$Operation"
    return $response
}

# 7. Lifecycle: draft -> active -> disabled -> active -> archived -> draft.
$currentETag = [string](Invoke-Lifecycle -Operation "activate" -ETag $currentETag -Reason "example activation" -Expected 200).Headers["ETag"]
$currentETag = [string](Invoke-Lifecycle -Operation "disable" -ETag $currentETag -Reason "example disable" -Expected 200).Headers["ETag"]
$currentETag = [string](Invoke-Lifecycle -Operation "activate" -ETag $currentETag -Reason "example reactivation" -Expected 200).Headers["ETag"]
$currentETag = [string](Invoke-Lifecycle -Operation "archive" -ETag $currentETag -Reason "example retirement" -Expected 200).Headers["ETag"]
$currentETag = [string](Invoke-Lifecycle -Operation "restore" -ETag $currentETag -Reason "example restoration" -Expected 200).Headers["ETag"]

# 8. Events.
$events = Invoke-Api -Method GET -Path "/api/v1/agents/$agentId/events?page_size=100"
Assert-Status -Response $events -Expected @(200) -Name "GET /agents/{id}/events"
$eventItems = (Read-Json $events).data.items
if ($eventItems.Count -lt 7) { throw "Expected at least 7 events, got $($eventItems.Count)." }
Write-Host "  events=$($eventItems.Count)" -ForegroundColor DarkGray

# 9. Expected errors.
$badToken = Invoke-Api -Method GET -Path "/api/v1/me" -Headers @{ Authorization = "Bearer invalid-example-token" }
Assert-Status -Response $badToken -Expected @(401) -Name "invalid token -> 401"

$randomAgent = [guid]::NewGuid().ToString()
$notFound = Invoke-Api -Method GET -Path "/api/v1/agents/$randomAgent"
Assert-Status -Response $notFound -Expected @(404) -Name "unknown id -> 404"

$duplicate = Invoke-Api -Method POST -Path "/api/v1/agents" -Body $createBody
Assert-Status -Response $duplicate -Expected @(409) -Name "duplicate slug -> 409"

$missingReason = Invoke-Lifecycle -Operation "archive" -ETag $currentETag -Reason "" -Expected 422
Assert-Status -Response $missingReason -Expected @(422) -Name "archive without reason -> 422"

if (-not [string]::IsNullOrWhiteSpace($WrongTenantId)) {
    $wrongHeaders = @{
        Authorization = "Bearer $AccessToken"
        "X-Tenant-ID" = $WrongTenantId
    }
    $forbidden = Invoke-Api -Method GET -Path "/api/v1/agents" -Headers $wrongHeaders
    Assert-Status -Response $forbidden -Expected @(403) -Name "tenant without membership -> 403"
}
else {
    Write-Host "SKIP 403 example (set EAOS_WRONG_TENANT_ID)." -ForegroundColor Yellow
}

# 10. Cleanup: archive, never physical delete.
$finalETag = [string](Invoke-Lifecycle -Operation "archive" -ETag $currentETag -Reason "example cleanup" -Expected 200).Headers["ETag"]
Write-Host "Archived example Agent $agentId with ETag $finalETag; no physical delete was attempted." -ForegroundColor Green
Write-Host "Principal: $($principal.id)" -ForegroundColor DarkGray
