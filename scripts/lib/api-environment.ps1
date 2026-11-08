# Shared host API environment construction and launcher.
# This file must never print values. It reads only an allowlist of app settings
# from the supplied env file; migration-owner keys are deliberately excluded.

$script:ProtectedApiEnvFile = 'C:\ProgramData\EAOS\config\api.env'

$script:ApiEnvAllowlist = @(
    "APP_NAME",
    "APP_VERSION",
    "ENVIRONMENT",
    "DEBUG",
    "LOG_LEVEL",
    "API_V1_PREFIX",
    "POSTGRES_HOST",
    "POSTGRES_PORT",
    "POSTGRES_DB",
    "APP_DB_USER",
    "APP_DB_PASSWORD",
    "DATABASE_POOL_SIZE",
    "DATABASE_POOL_TIMEOUT_SECONDS",
    "REDIS_URL",
    "OPA_URL",
    "READINESS_TIMEOUT_SECONDS",
    "API_CORS_ORIGINS",
    "OIDC_ISSUER_URL",
    "OIDC_AUDIENCE",
    "OIDC_JWKS_URL",
    "OIDC_ALLOWED_ALGORITHMS",
    "OIDC_JWKS_CACHE_TTL_SECONDS",
    "OIDC_JWKS_REFRESH_COOLDOWN_SECONDS",
    "OIDC_CLOCK_SKEW_SECONDS",
    "OIDC_HTTP_TIMEOUT_SECONDS",
    "OIDC_MAX_TOKEN_LENGTH",
    "DEEPSEEK_API_KEY",
    "DEEPSEEK_BASE_URL",
    "DEEPSEEK_MODEL",
    "DEEPSEEK_TIMEOUT_SECONDS"
)

$script:ApiSystemEnvAllowlist = @(
    "PATH",
    "PATHEXT",
    "SystemRoot",
    "WINDIR",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
    "HOMEDRIVE",
    "HOMEPATH",
    "COMSPEC",
    "PROGRAMDATA",
    "PROGRAMFILES",
    "COMMONPROGRAMFILES",
    "PUBLIC",
    "ALLUSERSPROFILE",
    "NUMBER_OF_PROCESSORS",
    "PROCESSOR_ARCHITECTURE",
    "OS",
    "UV_CACHE_DIR",
    "UV_PYTHON_INSTALL_DIR",
    "UV_TOOL_DIR"
)

function Read-ApiEnvFile {
    param([Parameter(Mandatory)][string]$EnvFile)

    if (-not (Test-Path -LiteralPath $EnvFile -PathType Leaf)) {
        throw "API env source does not exist: $EnvFile"
    }
    $allowed = [System.Collections.Generic.HashSet[string]]::new(
        [string[]]$script:ApiEnvAllowlist,
        [System.StringComparer]::Ordinal
    )
    $forbidden = [System.Collections.Generic.HashSet[string]]::new(
        [string[]]@(
            "POSTGRES_USER",
            "POSTGRES_PASSWORD",
            "KEYCLOAK_ADMIN_PASSWORD",
            "KEYCLOAK_TEST_USER_PASSWORD",
            "KEYCLOAK_DB_PASSWORD"
        ),
        [System.StringComparer]::Ordinal
    )
    $pairs = @{}
    $lineNumber = 0
    foreach ($rawLine in Get-Content -LiteralPath $EnvFile) {
        $lineNumber++
        $line = $rawLine.Trim()
        if ([string]::IsNullOrWhiteSpace($line) -or $line.StartsWith("#")) {
            continue
        }
        if ($line -notmatch '^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') {
            throw "Malformed API configuration at line ${lineNumber}"
        }
        $key = $matches[1]
        $value = $matches[2].Trim()
        if ($forbidden.Contains($key)) {
            throw "Forbidden migration/identity key in API configuration: $key"
        }
        if (-not $allowed.Contains($key)) {
            throw "API configuration key is not allowlisted: $key"
        }
        if ($pairs.ContainsKey($key)) {
            throw "Duplicate API configuration key: $key"
        }
        if ($value.Length -ge 2 -and (
            ($value.StartsWith('"') -and $value.EndsWith('"')) -or
            ($value.StartsWith("'") -and $value.EndsWith("'"))
        )) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        $pairs[$key] = $value
    }
    return $pairs
}

function New-ApiEnvironment {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$EnvFile,
        [hashtable]$Overrides = @{}
    )

    $source = Read-ApiEnvFile -EnvFile $EnvFile
    $environment = @{}

    foreach ($key in $script:ApiEnvAllowlist) {
        if ($source.ContainsKey($key)) {
            $environment[$key] = [string]$source[$key]
        }
    }
    foreach ($key in $script:ApiSystemEnvAllowlist) {
        $value = [Environment]::GetEnvironmentVariable($key, "Process")
        if (-not [string]::IsNullOrEmpty($value)) {
            $environment[$key] = $value
        }
    }
    foreach ($key in $Overrides.Keys) {
        if ($script:ApiEnvAllowlist -notcontains $key) {
            throw "API environment override is not allowlisted: $key"
        }
        $environment[$key] = [string]$Overrides[$key]
    }

    if (-not $environment.ContainsKey("APP_DB_USER") -or
        -not $environment.ContainsKey("APP_DB_PASSWORD")) {
        throw "APP_DB_USER and APP_DB_PASSWORD are required for the host API."
    }
    return $environment
}

function Start-ApiProcess {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$RepoRoot,
        [Parameter(Mandatory)][int]$Port,
        [string]$EnvFile = "",
        [string]$EnvironmentName = "",
        [string]$PostgresDb = "",
        [string]$OidcClockSkew = "",
        [string]$OidcJwksTtl = "",
        [string]$OidcCooldown = "",
        [string]$LogPath = "",
        [string]$ErrorLogPath = "",
        [switch]$Reload,
        [switch]$Wait
    )

    $launcher = Join-Path $PSScriptRoot "run-api-allowlisted.ps1"
    if (-not (Test-Path -LiteralPath $launcher -PathType Leaf)) {
        throw "API launcher is missing: $launcher"
    }
    if ([string]::IsNullOrWhiteSpace($EnvFile)) {
        $EnvFile = $script:ProtectedApiEnvFile
    }
    $arguments = @(
        "-NoProfile", "-File", $launcher,
        "-EnvFile", $EnvFile,
        "-Port", "$Port"
    )
    if (-not [string]::IsNullOrWhiteSpace($EnvironmentName)) {
        $arguments += @("-EnvironmentName", $EnvironmentName)
    }
    if (-not [string]::IsNullOrWhiteSpace($PostgresDb)) {
        $arguments += @("-PostgresDb", $PostgresDb)
    }
    if (-not [string]::IsNullOrWhiteSpace($OidcClockSkew)) {
        $arguments += @("-OidcClockSkew", $OidcClockSkew)
    }
    if (-not [string]::IsNullOrWhiteSpace($OidcJwksTtl)) {
        $arguments += @("-OidcJwksTtl", $OidcJwksTtl)
    }
    if (-not [string]::IsNullOrWhiteSpace($OidcCooldown)) {
        $arguments += @("-OidcCooldown", $OidcCooldown)
    }
    if ($Reload) {
        $arguments += "-Reload"
    }
    $startParameters = @{
        FilePath = (Get-Command pwsh -ErrorAction Stop).Source
        ArgumentList = $arguments
        WorkingDirectory = $RepoRoot
        PassThru = $true
        NoNewWindow = $true
    }
    if (-not [string]::IsNullOrWhiteSpace($LogPath)) {
        $startParameters.RedirectStandardOutput = $LogPath
    }
    if (-not [string]::IsNullOrWhiteSpace($ErrorLogPath)) {
        $startParameters.RedirectStandardError = $ErrorLogPath
    }
    $process = Start-Process @startParameters
    if ($null -eq $process) {
        throw "Could not start the allowlisted API launcher."
    }
    if ($Wait) {
        $process.WaitForExit()
        if ($process.ExitCode -ne 0) {
            throw "Allowlisted API launcher exited with code $($process.ExitCode)."
        }
    }
    return $process
}
