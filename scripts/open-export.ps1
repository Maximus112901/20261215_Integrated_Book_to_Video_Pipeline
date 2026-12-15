<#
.SYNOPSIS
Opens a book's export folder (out\<slug>\) in Explorer, ready for the manual KDP upload.

.DESCRIPTION
Without -Slug it picks the folder whose newest file is the most recent. It lists the files
and flags any of the six expected ones that are missing. It changes nothing.

.PARAMETER Slug
The book's slug (lowercase letters, digits and hyphens).

.PARAMETER NoOpen
List the files but do not open Explorer.

.EXAMPLE
.\scripts\open-export.ps1 -Slug garden
#>
[CmdletBinding()]
param(
    [string]$Slug,
    [switch]$NoOpen
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Fail([string]$Message) {
    # A plain message and a failing exit code, not PowerShell's stack trace.
    Write-Host "Error: $Message" -ForegroundColor Red
    exit 1
}

$root = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path -LiteralPath (Join-Path $root 'pyproject.toml'))) {
    Fail "pyproject.toml not found in $root; run this script from the repository."
}
$outRoot = Join-Path $root 'out'
$expected = 'interior.pdf', 'cover.pdf', 'listing.md', 'disclosure.md', 'provenance.json', 'book.json'

if ($Slug) {
    # The same rule as the web page, so a typed slug can never point outside out\.
    if ($Slug -cnotmatch '^[a-z0-9][a-z0-9-]{0,59}$') {
        Fail 'The slug uses lowercase letters, digits and hyphens only (max 60).'
    }
    $folder = Join-Path $outRoot $Slug
    if (-not (Test-Path -LiteralPath $folder -PathType Container)) {
        Fail "No export folder for '$Slug' under $outRoot. Export the book from the web page first."
    }
} else {
    $folders = @()
    if (Test-Path -LiteralPath $outRoot) { $folders = @(Get-ChildItem -LiteralPath $outRoot -Directory) }
    if ($folders.Count -eq 0) {
        Write-Host 'Nothing exported yet. Use the Export button on a book page first.'
        exit 0
    }
    # A folder's own timestamp does not change when a file inside is overwritten, so judge by files.
    $latest = $folders | Sort-Object {
        $newest = Get-ChildItem -LiteralPath $_.FullName -File |
            Measure-Object -Property LastWriteTime -Maximum
        if ($newest.Count -gt 0) { $newest.Maximum } else { $_.LastWriteTime }
    } -Descending | Select-Object -First 1
    $folder = $latest.FullName
}

Write-Host "Export folder: $folder"
$present = @(Get-ChildItem -LiteralPath $folder -File)
foreach ($name in $expected) {
    $file = $present | Where-Object { $_.Name -eq $name }
    if ($file) { Write-Host ("  {0,-16} {1,10:N0} bytes" -f $name, $file.Length) }
    else { Write-Host ("  {0,-16} MISSING" -f $name) }
}
if (-not $NoOpen) { Invoke-Item -LiteralPath $folder }
