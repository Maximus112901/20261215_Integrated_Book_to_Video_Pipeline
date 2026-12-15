<#
.SYNOPSIS
  Run the quality gate: ruff check, ruff format --check, pytest (including the hook tests),
  then the gates of the book and video members, each from its own folder.

.DESCRIPTION
  Prints CHECK PASSED, or CHECK FAILED: <step>, and exits non-zero on failure. With -Fix it
  first applies safe lint fixes and formats the code, which changes files.

.PARAMETER Fix
  Run `ruff check --fix` and `ruff format` before the gate.
.PARAMETER Quick
  Skip the gate and run only the tests under tests/, book/tests and video/tests.

.EXAMPLE
  .\check.ps1
.EXAMPLE
  .\check.ps1 -Fix
#>
#Requires -Version 5.1
[CmdletBinding()]
param(
    [switch] $Fix,
    [switch] $Quick
)

$ErrorActionPreference = 'Stop'
if ($Fix -and $Quick) { throw 'Use -Fix or -Quick, not both.' }

Push-Location $PSScriptRoot
try {
    if ($Quick) {
        & uv run pytest tests -q
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        & uv run --directory book pytest tests -q -n auto
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        & uv run --directory video pytest tests -q -n auto --dist loadfile
        exit $LASTEXITCODE
    }
    if ($Fix) {
        & uv run ruff check --fix
        & uv run ruff format
    }
    & uv run python scripts/check.py
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
