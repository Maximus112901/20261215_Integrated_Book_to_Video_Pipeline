<#
.SYNOPSIS
Copies the book database to a dated file. Never overwrites or deletes anything.

.DESCRIPTION
Uses SQLite's online backup, so the copy is consistent even while the web page is running
(a plain file copy could catch a half-written page). The source is opened read-only and the
copy is checked with PRAGMA integrity_check. Old backups are never removed; delete them
yourself when you no longer need them.

.PARAMETER Database
SQLite file to back up. Default: [storage] database in config.toml.

.PARAMETER To
Folder for the copy. Default: backups\ in the repository (git-ignored through *.db).

.EXAMPLE
.\scripts\backup-db.ps1
#>
[CmdletBinding()]
param(
    [string]$Database,
    [string]$To
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Fail([string]$Message) {
    # A plain message and a failing exit code, not PowerShell's stack trace.
    Write-Host "Error: $Message" -ForegroundColor Red
    exit 1
}

$provider = $ExecutionContext.SessionState.Path
if ($Database) { $Database = $provider.GetUnresolvedProviderPathFromPSPath($Database) }
if ($To) { $To = $provider.GetUnresolvedProviderPathFromPSPath($To) }

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path -LiteralPath (Join-Path $root 'pyproject.toml'))) {
    Fail "pyproject.toml not found in $root; run this script from the repository."
}
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Fail 'uv was not found. Run .\scripts\setup.ps1 first.'
}

# A fixed word stands for "use the default", because an empty argument is not passed reliably
# to a native command by every PowerShell version.
$useDefault = '::default::'
$sourceArg = if ($Database) { $Database } else { $useDefault }
$folderArg = if ($To) { $To } else { $useDefault }

$code = @'
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from puzzlebook.config import DEFAULT_CONFIG_PATH, load_config

DEFAULT = "::default::"
source_arg, folder_arg = sys.argv[1], sys.argv[2]
root = DEFAULT_CONFIG_PATH.parent
source = root / load_config().storage.database if source_arg == DEFAULT else Path(source_arg)
folder = root / "backups" if folder_arg == DEFAULT else Path(folder_arg)

if not source.is_file():
    sys.exit(f"No database at {source}")
folder.mkdir(parents=True, exist_ok=True)
target = folder / f"puzzlebook-{datetime.now():%Y%m%d-%H%M%S}.db"
if target.exists():
    sys.exit(f"{target} already exists; wait a second and run again")

reading = sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)
writing = sqlite3.connect(target)
try:
    reading.backup(writing)
    verdict = writing.execute("PRAGMA integrity_check").fetchone()[0]
finally:
    writing.close()
    reading.close()
if verdict != "ok":
    sys.exit(f"Copy written to {target}, but its integrity check said: {verdict}")
print(f"Backed up {source}")
print(f"      to {target} ({target.stat().st_size:,} bytes, integrity check ok)")
'@

# -I: isolated mode, so nothing in the current folder can shadow a module.
$code | & uv run python -I - $sourceArg $folderArg
exit $LASTEXITCODE
