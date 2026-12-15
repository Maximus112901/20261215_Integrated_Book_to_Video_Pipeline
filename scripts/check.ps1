<#
.SYNOPSIS
Runs the gate: ruff check, ruff format --check and pytest.

.PARAMETER Hooks
Also run the tests of the agent guardrail hooks (CLAUDE.md "Done").

.EXAMPLE
.\scripts\check.ps1 -Hooks
#>
[CmdletBinding()]
param([switch]$Hooks)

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
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($Hooks) {
    Write-Host "`n>>> hook tests"
    & uv run --with pytest pytest .claude/hooks/tests -q -p no:cacheprovider
    exit $LASTEXITCODE
}
