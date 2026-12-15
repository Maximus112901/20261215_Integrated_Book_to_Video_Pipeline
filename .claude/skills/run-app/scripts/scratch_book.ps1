<#
.SYNOPSIS
Makes a plain word search book in a scratch folder and builds its interior, for a check.

.DESCRIPTION
Runs new-book, type-list for each puzzle and build, always with --db and --out inside the scratch
folder, so the owner's database and out\ are not touched. The words are the tests' demo words,
with one multi-word entry. The typed lists are hand-typed test data, so never use this for a real
book.

.PARAMETER Scratch
Folder outside the repository. It is created if needed and must not hold s.db yet.

.PARAMETER Puzzles
Number of puzzles. Default 4.

.PARAMETER Seed
The book's seed. Default 1.

.EXAMPLE
.\.claude\skills\run-app\scripts\scratch_book.ps1 -Scratch $env:TEMP\puzzlebook-check
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Scratch,
    [ValidateRange(1, 100)][int]$Puzzles = 4,
    [int]$Seed = 1
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Fail([string]$Message) {
    Write-Host "Error: $Message" -ForegroundColor Red
    exit 1
}

$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..\..')).Path
$Scratch = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Scratch)
$inside = ([IO.Path]::GetFullPath($Scratch).TrimEnd('\') + '\').StartsWith(
    $repo.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)
if ($inside) { Fail 'Give a scratch folder outside the repository.' }
$database = Join-Path $Scratch 's.db'
if (Test-Path -LiteralPath $database) { Fail "$database exists; use a new scratch folder." }
New-Item -ItemType Directory -Force $Scratch | Out-Null

function Invoke-Cli([string[]]$Arguments) {
    uv run --project $repo python -m puzzlebook.cli --db $database @Arguments
    if ($LASTEXITCODE -ne 0) { Fail "The CLI failed at: $($Arguments[0])" }
}

$code = @'
import sys

sys.path.insert(0, sys.argv[1])
from demo_words import word_lists

lists = word_lists(int(sys.argv[2]))
lists[0][0] = "CANDY CANE"
for words in lists:
    print(",".join(words))
'@
$lists = @(uv run --project $repo python -I -c $code (Join-Path $repo 'tests') $Puzzles)
if ($LASTEXITCODE -ne 0) { Fail 'Could not make the word lists.' }

Invoke-Cli @('new-book', '--slug', 'scratch', '--title', 'Scratch Word Search',
    '--author', 'A. Author', '--theme', 'camping', '--seed', "$Seed", '--puzzles', "$Puzzles")
for ($i = 0; $i -lt $lists.Count; $i++) {
    Invoke-Cli @('type-list', '--book', 'scratch', '--subtheme', "Camp $($i + 1)",
        '--words', $lists[$i])
}
$out = Join-Path $Scratch 'out'
Invoke-Cli @('build', '--book', 'scratch', '--out', $out)

Write-Host "Database: $database"
Write-Host "Output:   $out"
