# Render the ART-D spike scene. Run from the repository root after character_spike.py.
#   pwsh -File .\scripts\spikes\hyperframes\character_render.ps1 [lint|snapshot|render]
param([string]$Step = "render")
$trial = "$PWD\work\hf_char"
New-Item -ItemType Directory -Force "$trial\tmp", "$trial\renders" | Out-Null
$env:HYPERFRAMES_NO_TELEMETRY = "1"; $env:DO_NOT_TRACK = "1"; $env:HYPERFRAMES_NO_UPDATE_CHECK = "1"
$env:HYPERFRAMES_NO_AUTO_INSTALL = "1"; $env:HYPERFRAMES_SKIP_SKILLS = "1"
$env:HYPERFRAMES_NO_OPTIONAL_INSTALL = "1"
$env:HYPERFRAMES_CONFIG_DIR = "$trial\config"; $env:HYPERFRAMES_CACHE_DIR = "$trial\cache"
$env:TEMP = "$trial\tmp"; $env:TMP = "$trial\tmp"
$cli = "$trial\node\node_modules\hyperframes\bin\hyperframes.mjs"
switch ($Step) {
    "lint" { node $cli lint "$trial\project" }
    "snapshot" { node $cli snapshot "$trial\project" --at 0.5,2.5,4.5 }
    default {
        $sw = [Diagnostics.Stopwatch]::StartNew()
        node $cli render "$trial\project" --workers 4 --output "$trial\renders\scene.mp4"
        "render seconds: $($sw.Elapsed.TotalSeconds)"
    }
}
