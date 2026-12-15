<#
.SYNOPSIS
Runs the gate: ruff check, ruff format --check and pytest.

.EXAMPLE
.\scripts\check.ps1
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Fail([string]$Message) {
    # A plain message and a failing exit code, not PowerShell's stack trace.
    Write-Host "Error: $Message" -ForegroundColor Red
    exit 1
}

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path -LiteralPath (Join-Path $root 'pyproject.toml'))) {
    Fail "pyproject.toml not found in $root; run this script from the repository."
}
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Fail 'uv was not found. Run .\scripts\setup.ps1 first.'
}

# scripts/check.py is the one place that lists the gate's steps; this only calls it.
& uv run python scripts/check.py
exit $LASTEXITCODE
