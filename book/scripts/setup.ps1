<#
.SYNOPSIS
First-run setup: checks uv, installs the project's packages and proves the package imports.

.DESCRIPTION
Safe to run again. It installs nothing outside this folder's .venv, creates no .env (v1 needs
no secrets) and never touches the database or out\.

.EXAMPLE
.\scripts\setup.ps1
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
    Write-Host 'uv is not installed. Install it from the "Installation" page of the uv documentation'
    Write-Host '(docs.astral.sh/uv), open a new PowerShell window, then run this script again.'
    exit 1
}
Write-Host ("uv: " + (& uv --version))

if (-not (Test-Path -LiteralPath (Join-Path $root 'config.toml'))) {
    Fail 'config.toml is missing; it holds the KDP rule values and is part of the repository.'
}

Write-Host "`n>>> uv sync"
& uv sync
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`n>>> import check"
& uv run python -c "import puzzlebook, puzzlebook.web.app; print('puzzlebook imports')"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nReady. Next:"
Write-Host '  .\scripts\start.ps1          start the web page'
Write-Host '  .\scripts\check.ps1          run the checks'
Write-Host '  .\scripts\backup-db.ps1      back up the database'
Write-Host '  .\scripts\open-export.ps1    open a book''s export folder'
