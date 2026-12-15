<#
.SYNOPSIS
Starts the Puzzle Book Factory web page and opens it in your browser.

.DESCRIPTION
Runs "puzzlebook serve" through uv. The page listens on 127.0.0.1 only (ADR 0010), so there is
no host option. Press Ctrl+C in this window to stop it.

.PARAMETER Port
Port to listen on. Default 8000.

.PARAMETER Database
SQLite file to use. Default: [storage] database in config.toml.

.PARAMETER Out
Folder for exports. Default: out\ in the repository.

.PARAMETER NoBrowser
Do not open the browser.

.EXAMPLE
.\scripts\start.ps1

.EXAMPLE
.\scripts\start.ps1 -Port 8001 -NoBrowser
#>
[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)][int]$Port = 8000,
    [string]$Database,
    [string]$Out,
    [switch]$NoBrowser
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Fail([string]$Message) {
    # A plain message and a failing exit code, not PowerShell's stack trace.
    Write-Host "Error: $Message" -ForegroundColor Red
    exit 1
}

# Relative paths are meant relative to where the owner typed the command, so resolve them
# before moving to the repository root.
if ($Database) { $Database = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Database) }
if ($Out) { $Out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Out) }

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path -LiteralPath (Join-Path $root 'pyproject.toml'))) {
    Fail "pyproject.toml not found in $root; run this script from the repository."
}
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Fail 'uv was not found. Run .\scripts\setup.ps1 first; it says how to install uv.'
}
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    Fail "Port $Port is already in use (is the app already running?). Pick another with -Port."
}

$cliArgs = @('run', 'python', '-m', 'puzzlebook.cli')
if ($Database) { $cliArgs += @('--db', $Database) }  # a top-level option: it goes before "serve"
$cliArgs += @('serve', '--port', $Port)
if ($Out) { $cliArgs += @('--out', $Out) }

$url = "http://127.0.0.1:$Port/"
Write-Host "Puzzle Book Factory: $url"
Write-Host ("Database: " + $(if ($Database) { $Database } else { 'from config.toml' }))
Write-Host ("Exports:  " + $(if ($Out) { $Out } else { Join-Path $root 'out' }))
Write-Host 'Press Ctrl+C to stop.'

try {
    if (-not $NoBrowser) {
        # Wait until the page answers, then open it; the job ends by itself after 15 seconds.
        $null = Start-Job -ScriptBlock {
            param($Address)
            for ($attempt = 0; $attempt -lt 30; $attempt++) {
                try {
                    $reply = Invoke-WebRequest -Uri $Address -UseBasicParsing -TimeoutSec 2
                    if ($reply.StatusCode -eq 200) { Start-Process $Address; return }
                } catch { $null = $_ }  # the server is not up yet
                Start-Sleep -Milliseconds 500
            }
        } -ArgumentList $url
    }
    & uv @cliArgs
    exit $LASTEXITCODE
} finally {
    Get-Job | Remove-Job -Force
}
