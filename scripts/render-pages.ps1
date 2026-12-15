<#
.SYNOPSIS
Renders pages of a PDF to PNG files so you can look at them, and prints the page count, page size
and whether every font is embedded. Changes nothing but the new image folder.

.DESCRIPTION
For checking an interior or cover by eye (run-app skill). PyMuPDF is fetched for this run only
(`uv run --with pymupdf`), so it is not a project dependency. Pages are numbered from 1.
The images go to a new folder, never into out\: by default a fresh folder under %TEMP%.

.PARAMETER Pdf
The PDF to read, for example out\<slug>\interior.pdf.

.PARAMETER Pages
Page numbers to render, for example 1,5,12. Default: page 1.

.PARAMETER All
Render every page (a 100-page book at 130 DPI is a few hundred MB).

.PARAMETER Dpi
Resolution of the images. Default 130, enough to read 9 pt text.

.PARAMETER To
Folder for the PNG files. It must not exist yet or must be empty.

.EXAMPLE
.\scripts\render-pages.ps1 -Pdf out\garden\interior.pdf -Pages 1,5,12
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Pdf,
    [int[]]$Pages = @(1),
    [switch]$All,
    [ValidateRange(36, 600)][int]$Dpi = 130,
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
$Pdf = $provider.GetUnresolvedProviderPathFromPSPath($Pdf)
if ($To) { $To = $provider.GetUnresolvedProviderPathFromPSPath($To) }
else { $To = Join-Path $env:TEMP ("puzzlebook-pages-{0:yyyyMMdd-HHmmss}" -f (Get-Date)) }

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path -LiteralPath $Pdf -PathType Leaf)) { Fail "No PDF at $Pdf" }
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Fail 'uv was not found. Run .\scripts\setup.ps1 first.'
}
# Images in out\ would be mistaken for one of the six export files.
$outRoot = [IO.Path]::GetFullPath((Join-Path $root 'out')).TrimEnd('\') + '\'
if (([IO.Path]::GetFullPath($To).TrimEnd('\') + '\').StartsWith($outRoot, [StringComparison]::OrdinalIgnoreCase)) {
    Fail 'Write the images outside out\ (the default is a folder under %TEMP%).'
}
if ((Test-Path -LiteralPath $To) -and (@(Get-ChildItem -LiteralPath $To -Force).Count -gt 0)) {
    Fail "$To is not empty; pick a new folder so nothing is overwritten."
}

# A fixed word stands for "every page": an empty argument is not passed reliably to a native command.
$pagesArg = if ($All) { 'all' } else { ($Pages -join ',') }

$code = @'
import sys
from pathlib import Path

import pymupdf

pdf_path, pages_arg, dpi, folder = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), Path(sys.argv[4])

with pymupdf.open(pdf_path) as document:
    count = document.page_count
    numbers = range(1, count + 1) if pages_arg == "all" else [int(n) for n in pages_arg.split(",")]
    bad = [number for number in numbers if not 1 <= number <= count]
    if bad:
        sys.exit(f"Page {bad[0]} is outside 1..{count}")

    first = document[0].rect
    print(f"{pdf_path.name}: {count} pages, page 1 is {first.width / 72:.3f} x {first.height / 72:.3f} in")
    # A font with no embedded file shows ext "n/a"; KDP needs every font embedded.
    loose = sorted({
        font[3] for page in document for font in page.get_fonts() if font[1] == "n/a"
    })
    print("Fonts: all embedded" if not loose else f"Fonts NOT embedded: {', '.join(loose)}")

    folder.mkdir(parents=True, exist_ok=True)
    for number in numbers:
        target = folder / f"page-{number:03d}.png"
        document[number - 1].get_pixmap(dpi=dpi).save(target)
        print(target)
'@

# -I: isolated mode, so nothing in the current folder can shadow a module.
$code | & uv run --with pymupdf python -I - $Pdf $pagesArg $Dpi $To
exit $LASTEXITCODE
